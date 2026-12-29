"""Native-language smoke tests for PROOF's explicit command runner.

These tests verify orchestration only: each native toolchain compiles or runs a
minimal project through commands declared in that project's .proof.toml.
They do not claim language-specific static analysis or security scanning.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(
    os.environ.get("PROOF_POLYGLOT_INTEGRATION") == "1",
    "native polyglot tests run in the dedicated toolchain CI job",
)
class NativePolyglotIntegrationTests(unittest.TestCase):
    def run_project(
        self,
        files: dict[str, str],
        checks: list[tuple[str, list[str]]],
        required_tools: tuple[str, ...],
        expected_output: str,
    ) -> None:
        missing = [tool for tool in required_tools if shutil.which(tool) is None]
        self.assertEqual(
            missing,
            [],
            f"CI toolchain is incomplete; missing executables: {', '.join(missing)}",
        )

        with tempfile.TemporaryDirectory(prefix="proof-polyglot-") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)

            for relative_path, content in files.items():
                target = root / relative_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8", newline="\n")

            config_lines = ["version = 1", ""]
            for name, command in checks:
                config_lines.extend(
                    [
                        "[[checks]]",
                        f"name = {json.dumps(name)}",
                        f"run = {json.dumps(command)}",
                        "timeout = 120",
                        "",
                    ]
                )
            (root / ".proof.toml").write_text(
                "\n".join(config_lines), encoding="utf-8", newline="\n"
            )

            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=PROOF Integration Tests",
                    "-c",
                    "user.email=proof-tests@example.invalid",
                    "commit",
                    "-q",
                    "-m",
                    "native integration fixture",
                ],
                cwd=root,
                check=True,
            )

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "proof.cli",
                    "check",
                    "--format",
                    "json",
                ],
                cwd=root,
                check=False,
                capture_output=True,
                text=True,
                timeout=180,
            )

            self.assertEqual(
                result.returncode,
                0,
                msg=f"PROOF failed for fixture. stdout={result.stdout}\nstderr={result.stderr}",
            )
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["summary"]["failed"], 0)
            self.assertEqual(report["summary"]["total"], len(checks) + 1)
            self.assertIn(expected_output, result.stderr)

    def test_rust_project(self) -> None:
        self.run_project(
            {"main.rs": 'fn main() { println!("PROOF_RUST_OK"); }\n'},
            [
                ("Rust compile", ["rustc", "main.rs", "-o", "proof-rust-fixture"]),
                ("Rust execute", ["./proof-rust-fixture"]),
            ],
            ("rustc",),
            "PROOF_RUST_OK",
        )

    def test_go_project(self) -> None:
        self.run_project(
            {
                "go.mod": "module proof-fixture\n\ngo 1.22\n",
                "main.go": (
                    'package main\nimport "fmt"\n'
                    'func main() { fmt.Println("PROOF_GO_OK") }\n'
                ),
            },
            [("Go run", ["go", "run", "."])],
            ("go",),
            "PROOF_GO_OK",
        )

    def test_java_project(self) -> None:
        self.run_project(
            {
                "Main.java": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    '        System.out.println("PROOF_JAVA_OK");\n'
                    "    }\n"
                    "}\n"
                )
            },
            [
                ("Java compile", ["javac", "Main.java"]),
                ("Java execute", ["java", "Main"]),
            ],
            ("javac", "java"),
            "PROOF_JAVA_OK",
        )

    def test_javascript_project(self) -> None:
        self.run_project(
            {"main.js": 'console.log("PROOF_NODE_OK");\n'},
            [("Node execute", ["node", "main.js"])],
            ("node",),
            "PROOF_NODE_OK",
        )

    def test_typescript_project(self) -> None:
        self.run_project(
            {
                "main.ts": (
                    'const message: string = "PROOF_TYPESCRIPT_OK";\\n'
                    "console.log(message);\\n"
                )
            },
            [
                (
                    "TypeScript compile",
                    [
                        "tsc",
                        "main.ts",
                        "--target",
                        "ES2020",
                        "--module",
                        "commonjs",
                        "--outDir",
                        "dist",
                    ],
                ),
                ("TypeScript execute", ["node", "dist/main.js"]),
            ],
            ("tsc", "node"),
            "PROOF_TYPESCRIPT_OK",
        )

    def test_cpp_project(self) -> None:
        self.run_project(
            {
                "main.cpp": (
                    "#include <iostream>\n"
                    "int main() { std::cout << \"PROOF_CPP_OK\\n\"; }\n"
                )
            },
            [
                (
                    "C++ compile",
                    ["c++", "-std=c++17", "main.cpp", "-o", "proof-cpp-fixture"],
                ),
                ("C++ execute", ["./proof-cpp-fixture"]),
            ],
            ("c++",),
            "PROOF_CPP_OK",
        )


if __name__ == "__main__":
    unittest.main()
