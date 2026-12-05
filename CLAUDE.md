# PROJECT: CausalRTL
A counterfactual debugging engine for RTL (Verilog/SystemVerilog) with a
verification-gated repair loop. Given a failing simulation, it finds WHY it
fails, proves each suspect with a counterfactual experiment, and proposes
patches that are verified by simulation and formal checks before being shown.

## NON-NEGOTIABLE PRINCIPLES
1. Every claim is checkable. The LLM may propose or explain; only deterministic
   engines (simulator, slicer, formal) may VERIFY. Unverified output is never
   shown as fact.
2. Honest scope. Maintain SUPPORTED.md with language-feature tiers:
   - Tier 1: synthesizable Verilog-2005 + core SV (always_ff/always_comb/
     always_latch, logic, packed arrays/structs, enums, parameters, generate,
     interfaces-lite, functions).
   - Tier 2: packages, typedefs, unpacked arrays, simple interfaces/modports,
     SVA subset (immediate + simple concurrent assertions).
   - Tier 3 (explicitly out of scope initially): full UVM class-based
     testbenches, DPI, randomization constraints, analog.
   Unsupported constructs must produce a clear "UNSUPPORTED: <construct>,
   <file:line>" diagnostic. Never silently ignore or guess.
3. Never invent APIs. Before using any library (slang/pyslang, Verilator,
   Icarus, cocotb, Yosys, SymbiYosys, Rust crates), check the installed
   version and read its docs/--help. If unsure, say so and write a small probe
   script to confirm behavior.
4. Tests first. Every module ships with unit tests, and every algorithm ships
   with a benchmark case from the bug corpus (Phase 3).
5. Determinism. Same inputs + same seed => same output. Pin tool versions.
   Record seeds, tool versions, and command lines in every result.
6. Fail safe. Subprocess timeouts, memory limits, sandboxed execution of
   untrusted RTL/testbenches, no shell injection (never build commands by
   string concatenation).
7. Small, reviewable steps. Work on one phase at a time. At the end of each
   phase, output: what was built, what was NOT built, known limitations,
   how to run the tests. Stop and ask if requirements are ambiguous.

## ARCHITECTURE (monorepo)
causalrtl/
  crates/trace/        Rust: VCD/FST reader, index, query API (+ PyO3 bindings)
  python/causalrtl/
    frontend/          slang (pyslang) -> elaborated model, dependency graph
    sim/               simulator adapters (Icarus, Verilator) behind one interface
    slicing/           static + dynamic slicing
    diff/              aligned run comparison, first divergence
    counterfactual/    experiment planner and runner
    localization/      SBFL + feature ranker
    repair/            patch proposer, applier, verification gate
    narrative/         LLM explanation layer (structured output only)
    api/               FastAPI service + job queue
    cli/               `causalrtl` command line
  web/                 React + TypeScript UI
  bench/               bug corpus, injection tools, evaluation harness
  docs/ SUPPORTED.md DESIGN.md
  .github/workflows/

## KEY TECHNICAL DECISIONS (do not change without asking)
- Parser/elaborator: slang via pyslang. tree-sitter only for editor features.
- Simulator abstraction: Icarus is 4-state and supports force/release
  (preferred for counterfactuals and X-propagation). Verilator is 2-state and
  fast (preferred for large regressions). Implement a SimulatorAdapter
  interface and capability flags (four_state, force_release, fst_output,
  public_signals). The counterfactual engine must consult capabilities and
  fall back to source-level mutation of a copy of the RTL when force/release
  is unavailable.
- Testbench driver: cocotb for Python-driven tests; plain SV testbenches
  supported via adapter.
- Formal: Yosys + SymbiYosys (bounded model check, equivalence via miter).
- Trace engine: Rust, memory-mapped, indexed by signal and time; must handle
  multi-GB traces without loading everything into RAM.
- Backend: Python 3.11+, FastAPI, SQLite for dev / Postgres for prod.
- Frontend: React + TS, canvas/WebGL waveform renderer, Cytoscape for graphs.
- LLM: behind an interface; structured (JSON-schema) outputs; no LLM call is
  ever on the critical path of verification.

## DEFINITION OF DONE (every phase)
Tests pass in CI, linters/type-checkers clean (ruff, mypy, clippy, tsc),
docs updated, SUPPORTED.md updated, a reproducible demo command exists.
