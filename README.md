<!-- PROOF: one verification command for every repository. -->

<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=700&size=36&duration=2600&pause=900&color=A7CD97&center=true&vCenter=true&repeat=true&width=760&height=62&lines=PROOF;One+command.+Every+check.;Know+what+passed.+Know+what+failed." alt="PROOF — One command. Every check." />

<p><strong>One predictable command to run your repository's checks locally and in CI.</strong></p>

<p>
  <a href="https://github.com/zayeralam/PROOF/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/zayeralam/PROOF/ci.yml?branch=main&style=flat-square&label=CI" alt="CI status" /></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/runtime%20dependencies-0-7C9A6D?style=flat-square" alt="Zero runtime dependencies" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-8A8F98?style=flat-square" alt="Apache 2.0 license" /></a>
</p>

<p>
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#roadmap">Roadmap</a>
</p>

</div>

---

## Why PROOF?

Tests, linters and build commands are scattered across scripts and CI files. PROOF gives them one explicit entry point—without replacing the tools a project already uses.

- **One command:** run the checks declared by the repository.
- **Language-agnostic:** use existing test, lint and build tools.
- **Predictable:** checks run in order, from the repository root.
- **Local-first:** no account, daemon or runtime dependencies.
- **CI-ready:** use the same command on a developer machine and in automation.

> PROOF reports the checks you ran. It does not certify that software is bug-free or secure.

## Quick start

**Requirements:** Python 3.11+, Git, and the tools your checks call.

Install PROOF from this repository:

```bash
git clone https://github.com/zayeralam/PROOF.git
cd PROOF
python -m pip install .
```

Move to the Git repository you want to verify:

```bash
cd path/to/your-project
proof init
```

Edit the generated `.proof.toml` and declare real project commands:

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

Run:

```bash
proof check
```

## How it works

```text
                 YOUR GIT REPOSITORY
                          |
                          v
                     proof check
                          |
              +-----------+-----------+
              v                       v
       Git whitespace check     .proof.toml checks
                                      |
                              +-------+-------+
                              v       v       v
                            tests    lint    build
                              |       |       |
                              +-------+-------+
                                      |
                                      v
                                  PASS / FAIL
```

PROOF checks tracked changes with `git diff --check HEAD`, enumerates non-ignored untracked files, and checks each untracked file without staging it. It then executes configured checks in their listed order. Git operations and configured commands have bounded timeouts.

## Configuration

The default file is `.proof.toml`.

| Key | Required | Meaning |
| --- | --- | --- |
| `version` | Yes | Must be `1`. |
| `checks` | No | Ordered array of check tables. |
| `checks[].name` | Yes | Unique, non-empty check name. |
| `checks[].run` | Yes | Non-empty array of command arguments. |
| `checks[].timeout` | No | Seconds; defaults to `120`, maximum `3600`. |

Use another config file:

```bash
proof check --config config/proof.toml
```

**Execution safety:** commands are argument arrays and run without a shell, but they still execute local programs. Only run configuration files you trust.

## CI

The included GitHub Actions matrix tests Python 3.11, 3.12 and 3.13 on Ubuntu, macOS and Windows.

Use the same command in your workflow:

```yaml
- name: Install PROOF
  run: python -m pip install .

- name: Verify repository
  run: proof check
```

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Every executed check passed. |
| `1` | A check failed, timed out or could not start. |
| `2` | The repository or configuration is invalid. |

## Machine-readable reports

Use `proof check --format json` to emit one JSON document on standard output. Configured command output is sent to standard error in this mode, so it cannot corrupt the report stream. The report includes a schema version, repository path, overall status, aggregate counts, notices, and an ordered result for each executed check. If no project checks are configured, a notice makes clear that only the built-in Git whitespace check ran.

Each check result records its name, kind (`builtin` or `configured`), argument-vector command, status (`passed`, `failed`, or `timed_out`), exit code, elapsed milliseconds, timeout, and an optional error message. Invalid repository/configuration input returns exit code `2` and a JSON error object.

The report schema is currently version `1`; consumers should check `schema_version` before interpreting fields. The published [JSON Schema](docs/schemas/report-v1.schema.json) defines both successful reports and invalid-invocation responses. Timing values are observational and are not deterministic.

## Roadmap

PROOF is an early foundation. Planned work:

- [ ] Detect project ecosystems and suggest checks—never execute guessed commands.
- [x] Include non-ignored untracked files in whitespace validation without modifying the Git index.
- [x] Emit structured results for editors and CI (JSON schema v1).
- [ ] Add transparent, opt-in dependency and supply-chain signals.
- [ ] Publish GitHub annotations and pull-request summaries.

Roadmap items are plans, not shipped capabilities.

## Current boundaries

Today PROOF provides Git whitespace validation for tracked staged/unstaged changes and non-ignored untracked files, ordered TOML-configured commands, bounded execution timeouts, human-readable output, versioned JSON reports and a cross-platform CI workflow.

It does not infer project commands, inspect program semantics, scan dependencies, analyze security or certify correctness. Ignored files are intentionally excluded from untracked-file validation. PROOF does not inspect program semantics, certify correctness, or guarantee security.

## Development

```bash
python -m pip install --no-deps .
python -m unittest discover -s tests -v
proof check
```

## License

Apache-2.0. See [LICENSE](LICENSE).

<div align="center">
  <sub>Make every check explicit. Make every run repeatable.</sub>
</div>
