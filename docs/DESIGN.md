# CausalRTL Design Overview

## Architecture
CausalRTL is organized as a monorepo with three language runtimes:
1. **Python (`python/causalrtl/`)**: orchestration, RTL frontend (`pyslang`),
   simulator adapters, slicing, differential analysis, counterfactual engine,
   localization, verified repair, narrative generation, FastAPI service, and CLI.
2. **Rust (`crates/trace/`)**: memory-mapped VCD/FST trace reader, indexer, and
   query engine exposed to Python via PyO3.
3. **Web (`web/`)**: React + TypeScript UI for waveforms, source slicing, causal
   graphs, suspect evidence, and patch review.

## Core Primitives (Phase 1)
- **Result / Error (`causalrtl.result`)**: Explicit `Ok` / `Err` result wrapper
  and `CausalError` structured error type with `code`, `message`, `context`, and
  `location` (`file:line` when applicable).
- **Structured Logging (`causalrtl.logging`)**: JSON-formatted or structured
  key-value logging with deterministic run metadata (`seed`, `tool_versions`).
- **Sandbox Runner (`causalrtl.sandbox`)**: Executes untrusted subprocesses
  without `shell=True`, enforcing wall-clock timeouts, memory limits (via
  `resource.setrlimit` on POSIX / Job Object or process monitoring on Windows),
  working-directory isolation, and captured stdout/stderr.
- **Environment Doctor (`causalrtl.doctor`)**: Probes required external tools
  (`iverilog`, `verilator`, `yosys`, `sby`, `z3`, `pyslang`, `cocotb`, `rustc`,
  `cargo`, `node`) and reports versions, capabilities, and actionable fixes.
