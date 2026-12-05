# Supported SystemVerilog / Verilog Feature Tiers

CausalRTL enforces an explicit, honest language scope. Constructs outside
supported tiers emit `UNSUPPORTED: <construct>, <file:line>` instead of being
silently ignored or guessed.

## Tier 1 (Core — Target for Phase 2+)
- Synthesizable Verilog-2005 (`always @(*)`, `always @(posedge/negedge ...)`, `assign`, `localparam`, `parameter`, `generate` / `genvar`)
- Core SystemVerilog:
  - `always_ff`, `always_comb`, `always_latch`
  - `logic` 4-state type
  - Packed arrays and packed structs
  - `enum` types
  - `parameter` / `localparam` and parameterized modules
  - `generate` blocks (`for`, `if`, `case`)
  - Functions (automatic/pure)
  - Interfaces-lite (simple signal bundles)

## Tier 2 (Planned — Later Phases)
- `package` and `import`
- `typedef`
- Unpacked arrays
- Simple `interface` with `modport`
- SVA subset: immediate assertions and simple concurrent assertions (`assert property`)

## Tier 3 (Explicitly Out of Scope Initially)
- Full UVM / class-based OOP testbenches
- DPI-C / VPI custom foreign calls
- Constrained randomization (`randomize() with ...`)
- Analog / Verilog-AMS
- `$system` or host-interacting system tasks (rejected by sandbox policy)

## Phase 1 Status
- Project scaffold, `causalrtl doctor`, and sandbox runner are implemented.
- RTL frontend elaboration (`pyslang`) is scheduled for Phase 2.
