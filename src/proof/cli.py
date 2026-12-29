"""Command-line interface for PROOF."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

DEFAULT_CONFIG = ".proof.toml"
DEFAULT_TIMEOUT = 120
MAX_TIMEOUT = 3600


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

    if data.get("version") != 1:
        raise ProofError(f"{path} must declare version = 1.")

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
            or any(not isinstance(part, str) or not part for part in command)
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


def run_command(name: str, command: list[str], cwd: Path, timeout: int) -> bool:
    """Run one explicitly configured command without invoking a shell."""
    print(f"\n[ RUN ] {name}: {' '.join(command)}", flush=True)

    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            check=False,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        print(f"[FAIL ] {name}: timed out after {timeout}s", file=sys.stderr)
        return False
    except OSError as exc:
        print(f"[FAIL ] {name}: could not start command: {exc}", file=sys.stderr)
        return False

    if result.returncode == 0:
        print(f"[ PASS ] {name}")
        return True

    print(f"[FAIL ] {name}: exited with status {result.returncode}", file=sys.stderr)
    return False


def run_git_whitespace_check(root: Path) -> bool:
    """Reject whitespace errors in staged and unstaged tracked changes."""
    print("\n[ RUN ] git diff --check HEAD", flush=True)

    try:
        result = subprocess.run(
            ["git", "diff", "--check", "HEAD"],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"[FAIL ] Git whitespace check could not run: {exc}", file=sys.stderr)
        return False

    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)

    if result.returncode == 0:
        print("[ PASS ] Git whitespace check")
        return True

    print("[FAIL ] Git whitespace check", file=sys.stderr)
    return False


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


def command_check(root: Path, config_argument: str | None) -> int:
    """Run built-in and repository-configured checks."""
    config_path = (root / config_argument).resolve() if config_argument else root / DEFAULT_CONFIG

    try:
        checks = load_config(config_path)
    except ProofError as exc:
        print(f"PROOF: {exc}", file=sys.stderr)
        return 2

    results = [run_git_whitespace_check(root)]
    for check in checks:
        results.append(
            run_command(
                check["name"],
                check["run"],
                root,
                check["timeout"],
            )
        )

    passed = sum(results)
    failed = len(results) - passed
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
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        root = repository_root()
    except ProofError as exc:
        print(f"PROOF: {exc}", file=sys.stderr)
        return 2

    if args.command == "init":
        return command_init(root)
    if args.command == "check":
        return command_check(root, args.config)

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
