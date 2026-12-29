# PROOF

**A tiny, local-first verification runner for software repositories.**

PROOF gives every repository one consistent command for running its own checks. It starts with a Git whitespace check, then runs the exact test, lint, build, or security commands you explicitly configure.

It is intentionally small: Python 3.11+, zero runtime dependencies, no daemon, no account, and no network calls.

> PROOF does not claim that a passing check proves software is bug-free. It makes the checks you choose repeatable and visible.

## Why PROOF?

Every project has its own toolchain. PROOF does not replace those tools or force a new framework on a repository. It gives them one predictable entry point.

- **Local-first:** checks run on your machine.
- **Language-agnostic:** configure commands for any toolchain available in your environment.
- **Explicit:** PROOF never guesses which tests or build commands your project should run.
- **Small:** standard-library implementation with no runtime dependencies.
- **CI-friendly:** the same command works locally and in continuous integration.

## Requirements

- Python 3.11 or newer
- Git available on `PATH`
- The tools required by your configured checks

## Install

From a clone of this repository:

```bash
python -m pip install .
```

## Quick start

Run these commands from any Git repository:

```bash
proof init
```

Open the generated `.proof.toml` and add the commands your project already uses:

```toml
version = 1

[[checks]]
name = "unit tests"
run = ["python", "-m", "unittest", "discover", "-s", "tests", "-v"]
timeout = 120

[[checks]]
name = "lint"
run = ["ruff", "check", "."]
timeout = 60
```

Then run:

```bash
proof check
```

PROOF always checks tracked staged and unstaged changes for Git whitespace errors. It then runs each configured check from the repository root, in the order listed.

## Configuration

The configuration file defaults to `.proof.toml`.

| Field | Required | Meaning |
| --- | --- | --- |
| `version` | Yes | Must be `1`. |
| `checks` | No | Ordered array of checks. |
| `checks[].name` | Yes | Unique, non-empty display name. |
| `checks[].run` | Yes | Non-empty array of command arguments. |
| `checks[].timeout` | No | Timeout in seconds; defaults to 120. Maximum: 3600. |

Commands are argument arrays, not shell strings. PROOF uses subprocess execution without a shell, from the repository root. This avoids shell interpolation, but configured commands are still executable code: only run configurations you trust.

Use another configuration path with:

```bash
proof check --config config/proof.toml
```

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Every executed check passed. |
| `1` | One or more checks failed, timed out, or could not start. |
| `2` | PROOF could not run because the repository or configuration was invalid. |

## Continuous integration

The repository's GitHub Actions workflow tests Python 3.11–3.13 on Linux, macOS, and Windows. In your own workflow, install PROOF and run the same command:

```yaml
- name: Install PROOF
  run: python -m pip install .

- name: Verify changes
  run: proof check
```

## Current scope

PROOF is an early foundation, not yet a universal correctness oracle. Today it provides:

1. A Git whitespace check for tracked staged and unstaged changes.
2. Ordered, explicitly configured project checks with per-command timeouts.
3. A small CLI and a cross-platform test workflow.

It does not yet inspect untracked files for whitespace errors, infer project commands, analyze program semantics, scan dependencies, or certify security. Those capabilities should only be added with clear behavior, tests, and measurable evidence.

## Development

```bash
python -m pip install --no-deps .
python -m unittest discover -s tests -v
proof check
```

## License

Apache-2.0. See [LICENSE](LICENSE).
