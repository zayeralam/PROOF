"""Tests for PROOF configuration and verification reporting."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from proof.cli import (
    ProofError,
    command_check,
    load_config,
    run_command,
    run_git_whitespace_check,
)


class LoadConfigTests(unittest.TestCase):
    def write_config(self, content: str) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / ".proof.toml"
        path.write_text(content, encoding="utf-8")
        return path

    def test_missing_config_returns_no_checks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(load_config(Path(directory) / "missing.toml"), [])

    def test_valid_config_is_loaded(self) -> None:
        path = self.write_config(
            'version = 1\n'
            '[[checks]]\n'
            'name = "tests"\n'
            'run = ["python", "-m", "unittest"]\n'
            'timeout = 45\n'
        )
        self.assertEqual(
            load_config(path),
            [{"name": "tests", "run": ["python", "-m", "unittest"], "timeout": 45}],
        )

    def test_rejects_unsupported_version(self) -> None:
        path = self.write_config("version = 2\n")
        with self.assertRaises(ProofError):
            load_config(path)

    def test_rejects_shell_string_command(self) -> None:
        path = self.write_config(
            'version = 1\n'
            '[[checks]]\n'
            'name = "unsafe"\n'
            'run = "echo hello"\n'
        )
        with self.assertRaises(ProofError):
            load_config(path)

    def test_rejects_duplicate_names(self) -> None:
        path = self.write_config(
            'version = 1\n'
            '[[checks]]\n'
            'name = "same"\n'
            'run = ["python", "--version"]\n'
            '[[checks]]\n'
            'name = "same"\n'
            'run = ["python", "--version"]\n'
        )
        with self.assertRaises(ProofError):
            load_config(path)

    def test_rejects_invalid_timeout(self) -> None:
        path = self.write_config(
            'version = 1\n'
            '[[checks]]\n'
            'name = "slow"\n'
            'run = ["python", "--version"]\n'
            'timeout = 0\n'
        )
        with self.assertRaises(ProofError):
            load_config(path)


class RunCommandTests(unittest.TestCase):
    def test_json_mode_returns_machine_readable_success(self) -> None:
        completed = subprocess.CompletedProcess(args=["tool"], returncode=0)
        with patch("proof.cli.subprocess.run", return_value=completed) as run:
            result = run_command("unit tests", ["tool"], Path.cwd(), 15, "json")

        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["kind"], "configured")
        self.assertEqual(run.call_args.kwargs["stdout"], sys.stderr)
        self.assertEqual(run.call_args.kwargs["stderr"], __import__("sys").stderr)

    def test_nonzero_exit_is_reported_as_failure(self) -> None:
        completed = subprocess.CompletedProcess(args=["tool"], returncode=7)
        with patch("proof.cli.subprocess.run", return_value=completed):
            result = run_command("unit tests", ["tool"], Path.cwd(), 15, "json")

        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["exit_code"], 7)
        self.assertEqual(result["error"], "exited with status 7")

    def test_timeout_is_reported_without_an_exit_code(self) -> None:
        error = subprocess.TimeoutExpired(cmd=["tool"], timeout=1)
        with patch("proof.cli.subprocess.run", side_effect=error):
            result = run_command("slow check", ["tool"], Path.cwd(), 1, "json")

        self.assertEqual(result["status"], "timed_out")
        self.assertIsNone(result["exit_code"])
        self.assertEqual(result["timeout_seconds"], 1)



class BuiltinCheckTests(unittest.TestCase):
    def test_git_timeout_is_reported_as_timed_out(self) -> None:
        error = subprocess.TimeoutExpired(
            cmd=["git", "diff", "--check", "HEAD"],
            timeout=30,
        )
        with patch("proof.cli.subprocess.run", side_effect=error):
            result = run_git_whitespace_check(Path.cwd(), "json")

        self.assertEqual(result["status"], "timed_out")
        self.assertIsNone(result["exit_code"])
        self.assertEqual(result["timeout_seconds"], 30)


    def test_untracked_file_whitespace_error_fails_check(self) -> None:
        tracked = subprocess.CompletedProcess(
            args=["git", "diff"], returncode=0, stdout="", stderr=""
        )
        untracked = subprocess.CompletedProcess(
            args=["git", "ls-files"],
            returncode=0,
            stdout=b"new file.py\0",
            stderr=b"",
        )
        whitespace = subprocess.CompletedProcess(
            args=["git", "diff"],
            returncode=3,
            stdout="new file.py:1: trailing whitespace.\n",
            stderr="",
        )
        with patch(
            "proof.cli.subprocess.run", side_effect=[tracked, untracked, whitespace]
        ) as run:
            result = run_git_whitespace_check(Path.cwd(), "json")
        self.assertEqual(result["status"], "failed")
        self.assertIn("new file.py", result["error"])
        self.assertEqual(run.call_count, 3)
        self.assertEqual(run.call_args_list[2].args[0][-1], "./new file.py")

    def test_clean_untracked_file_is_accepted(self) -> None:
        tracked = subprocess.CompletedProcess(
            args=["git", "diff"], returncode=0, stdout="", stderr=""
        )
        untracked = subprocess.CompletedProcess(
            args=["git", "ls-files"], returncode=0, stdout=b"new file.py\0", stderr=b""
        )
        clean = subprocess.CompletedProcess(
            args=["git", "diff"],
            returncode=1,
            stdout="",
            stderr="warning: LF will be replaced by CRLF",
        )
        with patch(
            "proof.cli.subprocess.run", side_effect=[tracked, untracked, clean]
        ) as run:
            result = run_git_whitespace_check(Path.cwd(), "json")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(run.call_count, 3)
        self.assertTrue(
            all(call.args[0][0:2] != ["git", "add"] for call in run.call_args_list)
        )

    def test_untracked_file_check_timeout_is_reported(self) -> None:
        tracked = subprocess.CompletedProcess(
            args=["git", "diff"], returncode=0, stdout="", stderr=""
        )
        untracked = subprocess.CompletedProcess(
            args=["git", "ls-files"], returncode=0, stdout=b"slow.txt\0", stderr=b""
        )
        timeout = subprocess.TimeoutExpired(cmd=["git", "diff"], timeout=30)
        with patch(
            "proof.cli.subprocess.run", side_effect=[tracked, untracked, timeout]
        ):
            result = run_git_whitespace_check(Path.cwd(), "json")
        self.assertEqual(result["status"], "timed_out")
        self.assertIsNone(result["exit_code"])

    def test_untracked_file_enumeration_timeout_is_reported(self) -> None:
        tracked = subprocess.CompletedProcess(args=["git", "diff"], returncode=0, stdout="", stderr="")
        timeout = subprocess.TimeoutExpired(cmd=["git", "ls-files", "--others"], timeout=30)
        with patch("proof.cli.subprocess.run", side_effect=[tracked, timeout]):
            result = run_git_whitespace_check(Path.cwd(), "json")
        self.assertEqual(result["status"], "timed_out")
        self.assertIsNone(result["exit_code"])


@unittest.skipUnless(shutil.which("git"), "Git is required for integration tests")
class UntrackedGitIntegrationTests(unittest.TestCase):
    def create_repository(self, directory: str) -> Path:
        root = Path(directory)
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        (root / "tracked.txt").write_text("baseline\n", encoding="utf-8")
        subprocess.run(
            [
                "git", "-c", "user.name=PROOF Tests",
                "-c", "user.email=proof-tests@example.invalid",
                "add", "tracked.txt",
            ],
            cwd=root,
            check=True,
        )
        subprocess.run(
            [
                "git", "-c", "user.name=PROOF Tests",
                "-c", "user.email=proof-tests@example.invalid",
                "commit", "-q", "-m", "initial",
            ],
            cwd=root,
            check=True,
        )
        return root

    def test_untracked_whitespace_is_detected_without_staging(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / "new file.py").write_bytes(b"value = 1  \n")

            result = run_git_whitespace_check(root, "json")

            self.assertEqual(result["status"], "failed")
            staged = subprocess.run(
                ["git", "diff", "--cached", "--name-only"],
                cwd=root,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(staged.stdout, "")

    def test_binary_untracked_file_is_not_misclassified_as_whitespace(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / "payload.bin").write_bytes(b"\x00\x01\x02\x03")

            result = run_git_whitespace_check(root, "json")

            self.assertEqual(result["status"], "passed")

    def test_clean_untracked_file_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / "new file.py").write_bytes(b"value = 1\n")

            result = run_git_whitespace_check(root, "json")

            self.assertEqual(result["status"], "passed")

    def test_ignored_files_are_not_checked(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
            subprocess.run(["git", "add", ".gitignore"], cwd=root, check=True)
            subprocess.run(
                [
                    "git", "-c", "user.name=PROOF Tests",
                    "-c", "user.email=proof-tests@example.invalid",
                    "commit", "-q", "-m", "ignore generated file",
                ],
                cwd=root,
                check=True,
            )
            (root / "ignored.txt").write_bytes(b"generated  \n")

            result = run_git_whitespace_check(root, "json")

            self.assertEqual(result["status"], "passed")


class JsonReportTests(unittest.TestCase):
    def test_check_emits_one_parseable_json_document(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".proof.toml").write_text(
                'version = 1\n'
                '[[checks]]\n'
                'name = "unit tests"\n'
                'run = ["python", "-m", "unittest"]\n',
                encoding="utf-8",
            )
            git_result = {
                "name": "Git whitespace check",
                "kind": "builtin",
                "command": ["git", "diff", "--check", "HEAD"],
                "status": "passed",
                "exit_code": 0,
                "duration_ms": 2,
                "timeout_seconds": 30,
                "error": None,
            }
            command_result = {
                "name": "unit tests",
                "kind": "configured",
                "command": ["python", "-m", "unittest"],
                "status": "passed",
                "exit_code": 0,
                "duration_ms": 12,
                "timeout_seconds": 120,
                "error": None,
            }
            output = StringIO()
            with (
                patch("proof.cli.run_git_whitespace_check", return_value=git_result),
                patch("proof.cli.run_command", return_value=command_result),
                redirect_stdout(output),
            ):
                exit_code = command_check(root, None, "json")

        report = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["tool"], "proof")
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["summary"], {"passed": 2, "failed": 0, "total": 2})
        self.assertEqual(report["notices"], [])
        self.assertEqual(len(report["checks"]), 2)

    def test_json_report_warns_when_no_project_checks_are_configured(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git_result = {
                "name": "Git whitespace check",
                "kind": "builtin",
                "command": ["git", "diff", "--check", "HEAD"],
                "status": "passed",
                "exit_code": 0,
                "duration_ms": 1,
                "timeout_seconds": 30,
                "error": None,
            }
            output = StringIO()
            with (
                patch("proof.cli.run_git_whitespace_check", return_value=git_result),
                redirect_stdout(output),
            ):
                exit_code = command_check(root, None, "json")

        report = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(report["summary"], {"passed": 1, "failed": 0, "total": 1})
        self.assertEqual(
            report["notices"],
            ["No project checks configured; only the built-in Git whitespace check ran."],
        )

    def test_invalid_config_emits_json_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".proof.toml").write_text("version = 2\n", encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                exit_code = command_check(root, None, "json")

        report = json.loads(output.getvalue())
        self.assertEqual(exit_code, 2)
        self.assertEqual(report["status"], "invalid")
        self.assertIn("version = 1", report["error"])


class StrictConfigValidationTests(unittest.TestCase):
    def write_config(self, content: str) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / ".proof.toml"
        path.write_text(content, encoding="utf-8")
        return path

    def test_version_must_be_integer_one_not_boolean_or_float(self) -> None:
        for invalid_version in ("true", "1.0"):
            with self.subTest(version=invalid_version):
                path = self.write_config(f"version = {invalid_version}\\n")
                with self.assertRaisesRegex(ProofError, "integer version = 1"):
                    load_config(path)

    def test_rejects_null_bytes_in_command_arguments(self) -> None:
        path = self.write_config(
            'version = 1\\n'
            '[[checks]]\\n'
            'name = "invalid argument"\\n'
            'run = ["python", "bad\\\\u0000arg"]\\n'
        )
        with self.assertRaisesRegex(ProofError, "non-empty string array"):
            load_config(path)


if __name__ == "__main__":
    unittest.main()
