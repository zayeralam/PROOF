<!--
  PROOF — repository verification, without another framework.
  The animated headline is rendered by readme-typing-svg.
-->

<div align="center">

<a href="https://github.com/zayeralam/PROOF">
  <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=700&size=34&duration=2600&pause=900&color=A7CD97&center=true&vCenter=true&repeat=true&width=760&height=58&lines=PROOF;One+command.+Your+checks.;Know+what+passed.+Know+what+failed." alt="PROOF — One command. Your checks." />
</a>

<p><strong>A tiny, local-first verification runner for software repositories.</strong></p>

<p>
  <a href="https://github.com/zayeralam/PROOF/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/zayeralam/PROOF/ci.yml?branch=work%2Finitial-core&style=flat-square&label=CI" alt="CI status" /></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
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

## The idea

Every repository has checks. Every team runs them differently.

**PROOF gives a repository one predictable command** to run its explicitly configured checks—locally and in CI—without replacing the tools already in use.

- **Local-first:** checks execute on your machine.
- **Language-agnostic:** call the tools your project already uses.
- **Explicit:** no guessed test commands or hidden project behavior.
- **Small:** Python standard library at runtime; no daemon or account.
- **CI-friendly:** one command locally and in continuous integration.

> A passing check is evidence about the checks you ran—not a proof that software is bug-free or secure.

## Quick start

**Requirements:** Python 3.11+, Git, and the tools used by your own checks.

Install PROOF from a clone:

```bash
python -m pip install .
```

Inside any Git repository:

```bash
proof init
```

Add the checks your project already uses to the generated `.proof.toml`:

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

Run the same entry point every time:

```bash
proof check
```

## How it works

<div align="center">

```text
                 YOUR GIT REPOSITORY
                          │
                          ▼
                    proof check
                          │
             ┌────────────┴────────────┐
             ▼                         ▼
     Git whitespace check      .proof.toml checks
                                       │
                              ┌────────┼────────┐
                              ▼        ▼        ▼
                            tests     lint     build
                              │        │        │
                              └────────┼────────┘
                                       ▼
                                PASS / FAIL
```

</div>

PROOF runs the built-in Git whitespace check, then executes configured checks in their listed order from the repository root. Each command has an explicit timeout.

## Configuration

The default configuration file is `.proof.toml`.

| Key | Required | Behavior |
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

**Execution safety:** commands are argument arrays and run without a shell, but they are still local programs. Only run configuration files you trust.

## CI

The included GitHub Actions workflow tests Python 3.11, 3.12, and 3.13 on Ubuntu, macOS, and Windows.

Use the same command in your own workflow:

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
| `1` | A check failed, timed out, or could not start. |
| `2` | The repository or configuration is invalid. |

## Roadmap

PROOF is an early foundation. The next work should make verification more useful without making it opaque:

- [ ] Detect project ecosystems and suggest checks without silently executing them.
- [ ] Improve whitespace and change validation, including untracked files.
- [ ] Add structured machine-readable results for editors and CI.
- [ ] Add language-aware checks behind explicit, testable interfaces.
- [ ] Add dependency and supply-chain signals with transparent evidence.
- [ ] Add GitHub annotations and pull-request summaries.

Ideas and reproducible bug reports are welcome. Roadmap items are plans, not shipped capabilities.

## Current boundaries

Today PROOF provides a Git whitespace check for tracked staged and unstaged changes, ordered TOML-configured commands, per-command timeouts, and a cross-platform test workflow.

It does **not** currently infer project commands, inspect program semantics, scan dependencies, analyze security, or certify correctness. It also does not check untracked files for whitespace errors.

## Development

```bash
python -m pip install --no-deps .
python -m unittest discover -s tests -v
proof check
```

## License

Apache-2.0. See [LICENSE](LICENSE).

---

<div align="center">
  <sub>Small surface. Explicit checks. Useful evidence.</sub>
</div>
