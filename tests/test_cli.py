"""Tests for PROOF configuration handling."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from proof.cli import ProofError, load_config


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


if __name__ == "__main__":
    unittest.main()
