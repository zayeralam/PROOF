# Runnable polyglot examples

These small projects demonstrate PROOF running real, language-native commands from explicit, version-controlled configuration files.

| Language | Project | Checks declared in its config |
| --- | --- | --- |
| Python | [python](python/) | Run the Python program |
| Rust | [rust](rust/) | Compile and run through Cargo |
| Go | [go](go/) | Run the Go program |
| Java | [java](java/) | Compile with `javac`, then run with `java` |
| JavaScript | [javascript](javascript/) | Run with Node.js |
| TypeScript | [typescript](typescript/) | TypeScript compile, then Node.js execution |
| C++ | [cpp](cpp/) | Compile with C++17 warnings enabled, then execute |
| C# / .NET | [dotnet](dotnet/) | Build and run with the .NET 8 SDK |

## Run an example

Install PROOF from the repository root:

```bash
python -m pip install --no-deps .
```

Install the toolchain for the language you want to try, then run its config from the repository root. For example:

```bash
proof check --config examples/polyglot/rust/.proof.toml
proof check --config examples/polyglot/typescript/.proof.toml
proof check --config examples/polyglot/dotnet/.proof.toml
```

Each command runs the repository's built-in Git whitespace check followed by the configured language commands. All configured paths are relative to the repository root. Build outputs go under the ignored `.build/`, `bin/` or `obj/` directories.

## What this demonstrates

PROOF is implemented in Python. These examples demonstrate that its explicit argument-vector runner can orchestrate existing toolchains across languages without a language-specific runtime adapter.

They are smoke examples, not benchmarks, language parsers, static analyzers, dependency scanners or security certifications. A passing example proves only that the declared commands completed successfully in the tested environment.
