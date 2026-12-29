<div align="center">

<a href="https://raw.githubusercontent.com/zayeralam/PROOF/main/assets/proof-ambient.svg">
  <img src="https://raw.githubusercontent.com/zayeralam/PROOF/main/assets/proof-ambient.svg" alt="PROOF — a softly animated illustration of explicit, repeatable repository verification" width="100%" />
</a>

# PROOF

**One command. Every declared check.**

A local-first verification runner that gives a repository one predictable entry point for its existing tests, linters and build commands.

<p>
  <a href="https://github.com/zayeralam/PROOF/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/zayeralam/PROOF/ci.yml?branch=main&style=flat-square&label=CI" alt="CI status" /></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <a href="examples/polyglot/"><img src="https://img.shields.io/badge/polyglot%20examples-8%20languages-78927D?style=flat-square" alt="Runnable examples in eight languages" /></a>
  <img src="https://img.shields.io/badge/runtime%20dependencies-0-78927D?style=flat-square" alt="Zero runtime dependencies" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-8A8F98?style=flat-square" alt="Apache 2.0 license" /></a>
</p>

[Quick start](#quick-start) · [How it works](#how-it-works) · [Configuration](#configuration) · [Runnable language examples](examples/polyglot/) · [Language guide](docs/language-neutral-verification.md) · [JSON reports](#machine-readable-reports) · [Roadmap](#roadmap)

<sub>The illustration uses low-motion animation in the README. <a href="https://raw.githubusercontent.com/zayeralam/PROOF/main/assets/proof-ambient.svg">Open the SVG directly</a> for its gentle pointer-hover response. GitHub renders README images as non-interactive images, so hover effects cannot run inside the embedded image.</sub>

</div>

---

## About

PROOF is a deterministic entry point for repository-level checks. Instead of remembering different commands or relying on undocumented local routines, contributors run one command against an explicit, version-controlled configuration.

It orchestrates existing tools; it does not replace them, invent checks, or claim that a passing run proves software is correct.

| Design principle | What it means |
| --- | --- |
| **Explicit execution** | Every project check is declared in `.proof.toml`. |
| **Deterministic ordering** | Configured checks run in declaration order from the repository root. |
| **No shell interpolation** | Commands are argument arrays, not shell strings. |
| **Bounded execution** | Git validation and configured checks have timeouts. |
| **Local-first** | No account, daemon or runtime package dependencies. |
| **Machine-readable** | Versioned JSON results are available for automation. |

## Quick start

**Requirements:** Python 3.11+, Git, and the tools your configured checks call.

Install PROOF:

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

Edit the generated `.proof.toml`:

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

Run the verification:

```bash
proof check
```

## How it works

```text
                   GIT REPOSITORY
                         |
                         v
                    proof check
                         |
             +-----------+-----------+
             |                       |
             v                       v
    Built-in Git validation    .proof.toml checks
             |                       |
    tracked + untracked         tests / lint / build
             |                       |
             +-----------+-----------+
                         |
                         v
                    PASS / FAIL
```

The built-in check runs `git diff --check HEAD` for tracked changes, then enumerates non-ignored untracked files and checks them without staging or modifying the Git index. Configured checks run afterward, in order.

## Configuration

The default configuration file is `.proof.toml`.

| Key | Required | Meaning |
| --- | --- | --- |
| `version` | Yes | Must be `1`. |
| `checks` | No | Ordered array of check tables. |
| `checks[].name` | Yes | Unique, non-empty check name. |
| `checks[].run` | Yes | Non-empty array of command arguments. |
| `checks[].timeout` | No | Seconds; defaults to `120`, maximum `3600`. |

Use a different configuration file:

```bash
proof check --config config/proof.toml
```

**Execution boundary:** PROOF does not invoke a shell, but configured commands still execute local programs with the current user's permissions. Only run configuration you trust.

## CI integration

The repository CI workflow tests Python 3.11, 3.12 and 3.13 on Ubuntu, macOS and Windows. A dedicated Ubuntu job runs native smoke tests and verifies committed, runnable example projects in Python, Rust, Go, Java, JavaScript, TypeScript, C++ and C#/.NET. The examples each have their own `.proof.toml` and can be run independently; see [examples/polyglot](examples/polyglot/).

Use the same command in your own workflow:

```yaml
- name: Install PROOF
  run: python -m pip install .

- name: Verify repository
  run: proof check
```

## Runnable polyglot examples

PROOF's CLI is implemented in Python. Its language-neutral command runner can orchestrate existing compilers and runtimes without embedding them or pretending to perform native static analysis.

The repository includes eight small, real projects with their own explicit configurations:

| Language | Example |
| --- | --- |
| Python | [Run with PROOF](examples/polyglot/python/) |
| Rust | [Run with PROOF](examples/polyglot/rust/) |
| Go | [Run with PROOF](examples/polyglot/go/) |
| Java | [Run with PROOF](examples/polyglot/java/) |
| JavaScript | [Run with PROOF](examples/polyglot/javascript/) |
| TypeScript | [Compile and run with PROOF](examples/polyglot/typescript/) |
| C++ | [Compile and run with PROOF](examples/polyglot/cpp/) |
| C# / .NET | [Build and run with PROOF](examples/polyglot/dotnet/) |

Run any example from the repository root after installing its required toolchain:

```bash
proof check --config examples/polyglot/rust/.proof.toml
```

These are executable smoke examples, not language parsers, automatic ecosystem detection, security scanners or correctness proofs. See the [polyglot example guide](examples/polyglot/README.md) for prerequisites and details.

## Machine-readable reports

Run:

```bash
proof check --format json
```

The command emits one JSON document on standard output. Configured command output is sent to standard error so it cannot corrupt the report stream.

Schema version `1` includes repository path, overall status, aggregate counts, notices and ordered per-check results. Each result records its command, status, exit code, elapsed time, timeout and optional error. The published [JSON Schema](docs/schemas/report-v1.schema.json) defines successful reports and invalid-invocation responses.

If no project checks are configured, the report explicitly states that only the built-in Git validation ran. Timing values are observational, not deterministic.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Every executed check passed. |
| `1` | A check failed, timed out or could not start. |
| `2` | The repository or configuration is invalid. |

## Roadmap

PROOF is an early-stage foundation. Planned work is deliberately separated from shipped behavior.

- [ ] Detect project ecosystems and suggest checks without silently executing guessed commands.
- [x] Validate non-ignored untracked files without modifying the Git index.
- [x] Publish structured JSON results with a versioned schema.
- [ ] Add opt-in, transparent dependency and supply-chain signals.
- [ ] Publish GitHub annotations and pull-request summaries.
- [ ] Design opt-in ecosystem adapters that generate explicit, reviewable execution plans; today, language-specific commands can already be declared directly in `.proof.toml`.

## Current boundaries

Today PROOF provides Git whitespace validation for tracked changes and non-ignored untracked files, ordered TOML-configured commands, bounded execution timeouts, human-readable output, versioned JSON reports and a cross-platform CI workflow.

It does **not** inspect program semantics, infer or run undeclared checks, scan dependencies, perform security analysis, or certify correctness. Git-ignored files are intentionally excluded from untracked-file validation.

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
