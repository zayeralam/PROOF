"""Command-line interface for PROOF."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

DEFAULT_CONFIG = ".proof.toml"
DEFAULT_TIMEOUT = 120
MAX_TIMEOUT = 3600
GIT_CHECK_TIMEOUT = 30
REPORT_SCHEMA_VERSION = 1


class ProofError(Exception):
    """Raised when repository or configuration input is invalid."""


def repository_root() -> Path:
    """Return the current Git worktree root."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProofError("Run PROOF inside a Git repository with Git installed.") from exc

    return Path(result.stdout.strip()).resolve()


def load_config(path: Path) -> list[dict[str, Any]]:
    """Load and validate configured checks without executing them."""
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except FileNotFoundError:
        return []
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ProofError(f"Cannot read {path}: {exc}") from exc

    version = data.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version != 1:
        raise ProofError(f"{path} must declare integer version = 1.")

    checks = data.get("checks", [])
    if not isinstance(checks, list):
        raise ProofError(f"{path}: checks must be an array of tables.")

    validated: list[dict[str, Any]] = []
    names: set[str] = set()

    for index, check in enumerate(checks, start=1):
        if not isinstance(check, dict):
            raise ProofError(f"Check {index} must be a table.")

        name = check.get("name")
        command = check.get("run")
        timeout = check.get("timeout", DEFAULT_TIMEOUT)

        if not isinstance(name, str) or not name.strip():
            raise ProofError(f"Check {index} needs a non-empty name.")
        if name in names:
            raise ProofError(f"Duplicate check name: {name}.")
        if (
            not isinstance(command, list)
            or not command
            or any(
                not isinstance(part, str) or not part or "\x00" in part
                for part in command
            )
        ):
            raise ProofError(f"Check '{name}' run must be a non-empty string array.")
        if isinstance(timeout, bool) or not isinstance(timeout, int):
            raise ProofError(f"Check '{name}' timeout must be an integer.")
        if not 1 <= timeout <= MAX_TIMEOUT:
            raise ProofError(
                f"Check '{name}' timeout must be between 1 and {MAX_TIMEOUT} seconds."
            )

        names.add(name)
        validated.append({"name": name, "run": command, "timeout": timeout})

    return validated


def make_check_result(
    *,
    name: str,
    kind: str,
    command: list[str],
    status: str,
    exit_code: int | None,
    duration_ms: int,
    timeout_seconds: int,
    error: str | None = None,
) -> dict[str, Any]:
    """Build one versioned-report-compatible check result."""
    return {
        "name": name,
        "kind": kind,
        "command": command,
        "status": status,
        "exit_code": exit_code,
        "duration_ms": duration_ms,
        "timeout_seconds": timeout_seconds,
        "error": error,
    }


def run_command(
    name: str,
    command: list[str],
    cwd: Path,
    timeout: int,
    output_format: str = "text",
) -> dict[str, Any]:
    """Run one explicitly configured command without invoking a shell."""
    if output_format == "text":
        print(f"\n[ RUN ] {name}: {' '.join(command)}", flush=True)

    started = time.monotonic()
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            check=False,
            text=True,
            timeout=timeout,
            stdout=None if output_format == "text" else sys.stderr,
            stderr=None if output_format == "text" else sys.stderr,
        )
    except subprocess.TimeoutExpired:
        duration_ms = round((time.monotonic() - started) * 1000)
        error = f"timed out after {timeout}s"
        if output_format == "text":
            print(f"[FAIL ] {name}: {error}", file=sys.stderr)
        return make_check_result(
            name=name,
            kind="configured",
            command=command,
            status="timed_out",
            exit_code=None,
            duration_ms=duration_ms,
            timeout_seconds=timeout,
            error=error,
        )
    except OSError as exc:
        duration_ms = round((time.monotonic() - started) * 1000)
        error = f"could not start command: {exc}"
        if output_format == "text":
            print(f"[FAIL ] {name}: {error}", file=sys.stderr)
        return make_check_result(
            name=name,
            kind="configured",
            command=command,
            status="failed",
            exit_code=None,
            duration_ms=duration_ms,
            timeout_seconds=timeout,
            error=error,
        )

    duration_ms = round((time.monotonic() - started) * 1000)
    if result.returncode == 0:
        if output_format == "text":
            print(f"[ PASS ] {name}")
        return make_check_result(
            name=name,
            kind="configured",
            command=command,
            status="passed",
            exit_code=0,
            duration_ms=duration_ms,
            timeout_seconds=timeout,
        )

    error = f"exited with status {result.returncode}"
    if output_format == "text":
        print(f"[FAIL ] {name}: {error}", file=sys.stderr)
    return make_check_result(
        name=name,
        kind="configured",
        command=command,
        status="failed",
        exit_code=result.returncode,
        duration_ms=duration_ms,
        timeout_seconds=timeout,
        error=error,
    )


def run_git_whitespace_check(
    root: Path,
    output_format: str = "text",
) -> dict[str, Any]:
    """Reject whitespace errors in tracked and non-ignored untracked files."""
    command = ["git", "diff", "--check", "HEAD"]
    if output_format == "text":
        print("\n[ RUN ] Git whitespace check (tracked and untracked)", flush=True)

    started = time.monotonic()

    def remaining_timeout() -> float:
        remaining = GIT_CHECK_TIMEOUT - (time.monotonic() - started)
        if remaining <= 0:
            raise subprocess.TimeoutExpired(command, GIT_CHECK_TIMEOUT)
        return remaining

    try:
        tracked = subprocess.run(
            command, cwd=root, check=False, capture_output=True,
            text=True, timeout=remaining_timeout(),
        )
        if tracked.returncode != 0:
            diagnostic = "".join(part for part in (tracked.stdout, tracked.stderr) if part)
            if diagnostic:
                print(diagnostic, end="", file=sys.stderr)
            return make_check_result(
                name="Git whitespace check", kind="builtin", command=command,
                status="failed", exit_code=tracked.returncode,
                duration_ms=round((time.monotonic() - started) * 1000),
                timeout_seconds=GIT_CHECK_TIMEOUT,
                error="Git reported whitespace errors in tracked changes.",
            )

        untracked = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard", "-z"],
            cwd=root, check=False, capture_output=True,
            timeout=remaining_timeout(),
        )
        if untracked.returncode != 0:
            detail = untracked.stderr.decode("utf-8", errors="replace").strip()
            error = detail or "Git could not enumerate untracked files."
            if output_format == "text":
                print(f"[FAIL ] {error}", file=sys.stderr)
            return make_check_result(
                name="Git whitespace check", kind="builtin", command=command,
                status="failed", exit_code=untracked.returncode,
                duration_ms=round((time.monotonic() - started) * 1000),
                timeout_seconds=GIT_CHECK_TIMEOUT, error=error,
            )

        paths = [os.fsdecode(item) for item in untracked.stdout.split(b"\0") if item]
        for path in paths:
            result = subprocess.run(
                ["git", "diff", "--no-index", "--check", "--", "/dev/null", f"./{path}"],
                cwd=root, check=False, capture_output=True, text=True,
                timeout=remaining_timeout(),
            )
            # --no-index returns 1 for an ordinary difference. With --check,
            # whitespace diagnostics are written to stdout and use a larger
            # exit status. Git may emit benign autocrlf warnings on stderr.
            if result.returncode not in (0, 1) or result.stdout:
                diagnostic = result.stdout or result.stderr
                if diagnostic:
                    print(diagnostic, end="", file=sys.stderr)
                return make_check_result(
                    name="Git whitespace check", kind="builtin", command=command,
                    status="failed", exit_code=result.returncode,
                    duration_ms=round((time.monotonic() - started) * 1000),
                    timeout_seconds=GIT_CHECK_TIMEOUT,
                    error=f"Git reported a whitespace or diff error in untracked file: {path}",
                )

    except subprocess.TimeoutExpired:
        error = f"timed out after {GIT_CHECK_TIMEOUT}s"
        if output_format == "text":
            print(f"[FAIL ] Git whitespace check: {error}", file=sys.stderr)
        return make_check_result(
            name="Git whitespace check", kind="builtin", command=command,
            status="timed_out", exit_code=None,
            duration_ms=round((time.monotonic() - started) * 1000),
            timeout_seconds=GIT_CHECK_TIMEOUT, error=error,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        error = f"Git whitespace check could not run: {exc}"
        if output_format == "text":
            print(f"[FAIL ] {error}", file=sys.stderr)
        return make_check_result(
            name="Git whitespace check", kind="builtin", command=command,
            status="failed", exit_code=None,
            duration_ms=round((time.monotonic() - started) * 1000),
            timeout_seconds=GIT_CHECK_TIMEOUT, error=error,
        )

    if output_format == "text":
        print("[ PASS ] Git whitespace check")
    return make_check_result(
        name="Git whitespace check", kind="builtin", command=command,
        status="passed", exit_code=0,
        duration_ms=round((time.monotonic() - started) * 1000),
        timeout_seconds=GIT_CHECK_TIMEOUT,
    )


def emit_json_report(report: dict[str, Any]) -> None:
    """Write a single machine-readable JSON document to standard output."""
    print(json.dumps(report, indent=2, sort_keys=True))


def emit_error_report(error: str) -> None:
    """Write a machine-readable error report for invalid invocations."""
    emit_json_report(
        {
            "schema_version": REPORT_SCHEMA_VERSION,
            "tool": "proof",
            "status": "invalid",
            "error": error,
        }
    )


def command_init(root: Path) -> int:
    """Create a starter config without replacing an existing file."""
    target = root / DEFAULT_CONFIG
    if target.exists():
        print(f"{DEFAULT_CONFIG} already exists; leaving it unchanged.", file=sys.stderr)
        return 1

    content = """# PROOF checks are explicit commands run from the repository root.
# Commands are argument arrays, not shell strings.
version = 1

# Example:
# [[checks]]
# name = "unit tests"
# run = ["python", "-m", "unittest", "discover", "-s", "tests", "-v"]
# timeout = 120
"""
    try:
        target.write_text(content, encoding="utf-8", newline="\n")
    except OSError as exc:
        print(f"Cannot create {target}: {exc}", file=sys.stderr)
        return 2

    print(f"Created {DEFAULT_CONFIG}. Add the checks your project actually uses.")
    return 0


def command_check(
    root: Path,
    config_argument: str | None,
    output_format: str = "text",
) -> int:
    """Run built-in and repository-configured checks."""
    config_path = (
        (root / config_argument).resolve() if config_argument else root / DEFAULT_CONFIG
    )

    try:
        checks = load_config(config_path)
    except ProofError as exc:
        if output_format == "json":
            emit_error_report(str(exc))
        else:
            print(f"PROOF: {exc}", file=sys.stderr)
        return 2

    results = [run_git_whitespace_check(root, output_format)]
    for check in checks:
        results.append(
            run_command(
                check["name"],
                check["run"],
                root,
                check["timeout"],
                output_format,
            )
        )

    passed = sum(result["status"] == "passed" for result in results)
    failed = len(results) - passed
    overall_status = "passed" if failed == 0 else "failed"

    if output_format == "json":
        emit_json_report(
            {
                "schema_version": REPORT_SCHEMA_VERSION,
                "tool": "proof",
                "repository": str(root),
                "status": overall_status,
                "summary": {
                    "passed": passed,
                    "failed": failed,
                    "total": len(results),
                },
                "notices": (
                    []
                    if checks
                    else [
                        "No project checks configured; only the built-in Git whitespace check ran."
                    ]
                ),
                "checks": results,
            }
        )
    else:
        print(f"\nPROOF: {passed} passed, {failed} failed.")
        if not checks:
            print(f"No project checks configured. Add checks to {DEFAULT_CONFIG}.")

    return 0 if failed == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="proof",
        description="Verify repository changes with small, explicit checks.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="create a starter .proof.toml")

    check_parser = subparsers.add_parser("check", help="run repository checks")
    check_parser.add_argument(
        "--config",
        help=f"configuration file relative to the repository root (default: {DEFAULT_CONFIG})",
    )
    check_parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="output format (default: text)",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        root = repository_root()
    except ProofError as exc:
        if args.command == "check" and args.format == "json":
            emit_error_report(str(exc))
        else:
            print(f"PROOF: {exc}", file=sys.stderr)
        return 2

    if args.command == "init":
        return command_init(root)
    if args.command == "check":
        return command_check(root, args.config, args.format)

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
