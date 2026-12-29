# Language-neutral verification

PROOF does not need a separate runtime adapter for every programming language. Its current execution model is already language-neutral: each repository declares an ordered list of argument-vector commands in `.proof.toml`, and PROOF executes those commands from the repository root.

This is **command orchestration**, not native language analysis. PROOF does not parse source code, infer project type, install toolchains, resolve dependencies, or certify program correctness.

## Runnable reference projects

The repository contains complete, small projects—not just command snippets—for [Python](../examples/polyglot/python/), [Rust](../examples/polyglot/rust/), [Go](../examples/polyglot/go/), [Java](../examples/polyglot/java/), [JavaScript](../examples/polyglot/javascript/), [TypeScript](../examples/polyglot/typescript/), [C++](../examples/polyglot/cpp/) and [C#/.NET](../examples/polyglot/dotnet/). Each project has a dedicated `.proof.toml` that invokes its real toolchain. The [example index](../examples/polyglot/README.md) explains prerequisites and commands.

CI runs every committed example using `proof check --config examples/polyglot/<language>/.proof.toml`. Build outputs are directed to ignored output directories where applicable.

## Example checks

Copy only the checks that match tools and scripts already defined by your repository. These commands are examples, not universal project defaults.

```toml
version = 1

[[checks]]
name = "Python tests"
run = ["python", "-m", "unittest", "discover", "-s", "tests", "-v"]
timeout = 120

[[checks]]
name = "Rust tests"
run = ["cargo", "test", "--locked"]
timeout = 300

[[checks]]
name = "Go tests"
run = ["go", "test", "./..."]
timeout = 300

[[checks]]
name = "Java Maven verification"
run = ["mvn", "--batch-mode", "verify"]
timeout = 600

[[checks]]
name = "JavaScript or TypeScript project tests"
run = ["npm", "test"]
timeout = 300

[[checks]]
name = "C and C++ build"
run = ["cmake", "--build", "build", "--parallel"]
timeout = 600

[[checks]]
name = "C and C++ tests"
run = ["ctest", "--test-dir", "build", "--output-on-failure"]
timeout = 300

[[checks]]
name = ".NET tests"
run = ["dotnet", "test"]
timeout = 600
```

### Preconditions

- Python: the selected interpreter and test package must be installed; change the discovery arguments to match the repository.
- Rust: Cargo and the Rust toolchain must be installed. `--locked` requires a committed `Cargo.lock`.
- Go: the Go toolchain and a valid module/workspace must be present.
- Java/Maven: a Maven project and Maven executable or wrapper must be available. For Gradle, declare the repository's actual Gradle wrapper command instead.
- JavaScript/TypeScript: Node.js and npm must be installed, and `package.json` must define a meaningful `test` script. PROOF does not assume TypeScript is tested merely because it is present.
- C/C++: the `build` directory must already contain a configured CMake build tree; CTest must have been enabled and tests registered by the project.
- .NET: the .NET SDK must be installed and the repository must contain a testable solution or project.

A check that does not apply to a repository should not be copied into its configuration. PROOF does not skip missing tools or silently substitute another command.

## Execution and security model

1. **Argument vectors only.** `run` is a non-empty array of strings. PROOF passes it to the process API without a shell. Shell syntax such as pipes, redirection, glob expansion, command substitution, and `&&` is not interpreted.
2. **No privilege boundary.** A configured command runs as the current user, with that user's filesystem and network permissions. Avoid running untrusted configuration. A no-shell invocation prevents shell interpolation; it does not make the invoked program safe.
3. **Explicit trust.** Review `.proof.toml` like executable build configuration. A malicious command can still delete files, exfiltrate accessible data, or invoke other programs.
4. **Bounded runtime.** Every configured check has a timeout. Timeouts bound the wait; they do not sandbox or forcibly contain every possible descendant process.
5. **No implicit installation.** PROOF does not install compilers, packages, plugins, or dependencies. This avoids hidden network access and changes to the environment.
6. **Stable order.** Checks execute in declaration order from the repository root. A failed check is reported; it does not make later commands safe or undo earlier side effects.
7. **Machine-readable results.** Each configured command is represented in the versioned JSON report with its status, exit code, elapsed time, timeout, and error when applicable.

## What language support means today

| Capability | Current status |
| --- | --- |
| Run a declared Python, Rust, Go, Java, JavaScript/TypeScript, C/C++, or .NET command | Supported through the generic command runner, if the toolchain is installed; runnable examples are maintained in this repository |
| Parse language syntax or type-check automatically | Not provided |
| Detect an ecosystem and choose commands automatically | Not provided |
| Install or update dependencies | Not provided |
| Perform SAST, dependency auditing, or secret scanning | Not provided |
| Prove memory safety, absence of vulnerabilities, or program correctness | Not provided |

## Future adapter design constraints

If PROOF later introduces first-class ecosystem adapters, they should produce a reviewable execution plan before running anything. An adapter must not silently install tools, fetch remote code, infer privileged commands, or weaken the existing timeout and reporting guarantees. Each adapter should have isolated tests, documented toolchain prerequisites, explicit opt-in, and cross-platform CI coverage.

A native implementation in Rust would not, by itself, create a security boundary. Any future process isolation must rely on documented operating-system mechanisms and must clearly state platform-specific limitations.
