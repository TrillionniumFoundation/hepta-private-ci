# HIA standalone programs: normative executable profiles

This document defines the independently checked primitive
`hepta.hia.program.v1` through `hepta.hia.program.v8` profiles and the distinct
structural nominal input namespaces `hepta.hia.composite.v1`,
`hepta.hia.composite.v2` and `hepta.hia.composite.v3`. Their
executable admission authority is `hepta.hia_program.verify_core` (also exposed
as `hepta.core.verify_core` and `verify_program`). The direct interpreter and
LLVM backend consume the same immutable, reverified program bytes. No original
Hepta, C, C++, Rust or assembly source is required to admit or execute this
program. A caller-provided hash, proof claim or producer receipt grants no
additional permission. Composite v1 input is structurally elaborated into
primitive v6; composite v2/v3 inputs are elaborated into primitive v7. In all cases
the complete resulting core is independently rechecked. Admission does not
depend on a source-language checker or a producer's assertion.

This is a typed, resource-aware assembly/IR for agent editing. It deliberately
retains explicit values, control-flow edges, calls and resource instructions;
it does not ask a model to infer invisible ownership from machine addresses.
The accepted profile is finite. It is not a proof of full Rust soundness,
arbitrary C/C++ equivalence, or optimal machine code.

## Standalone executable authority and explicit frontends

```mermaid
flowchart TD
  A["AI-authored HIA"] --> V["verify_core"]
  B["Legacy executable Core"] --> D["Authenticate and decode operations"]
  D --> S["Checked AST lowering"]
  C["Legacy HIA scalar SSA"] --> P["Authenticate and translate PHIs"]
  S --> V
  P --> V
  V --> I["Core interpreter"]
  V --> L["Direct LLVM"]
  L --> N["Qualified native target"]
```

`hepta.core.from_executable_core` first checks the old source-bound envelope,
decodes its actual executable operations and lowers the decoded, checked AST.
`hepta.core.from_scalar_core` first authenticates the old SSA envelope, then
translates its actual instructions, predecessor-selected PHIs and edges. A
backwards liveness pass makes every cross-block input explicit. It never
substitutes default zero values for unavailable predecessor data. The old
resource gate is preserved during import; new ownership and loan rules then
check the executable result itself.

`hia_program_source.lower_source` is a frontend. Source inference and
source-level `semantic_ir.py` remain relevant to that frontend and to the
broader historical Rust/C paths. They do not become authorities for a submitted
standalone HIA program. The old commands remain compatibility paths with their
original documented scopes. Unsupported source constructs must reject during
lowering; their existence in the Rust reference frontend does not enable them
in this core.

These boundaries apply to the standalone path. They do not reroute every
historical compiler command through `verify_core`. The similarly named
representations have different responsibilities:

| Representation or entry | Current responsibility | Relationship to standalone HIA |
| --- | --- | --- |
| [`semantic_ir.py`](../hepta/semantic_ir.py), `hepta.hsir.v0` | Canonical snapshot of checked source syntax, types, effects and external obligations | Source-bound frontend representation; neither an independently executable Core nor a backend-refinement proof |
| [`hsir.py`](../hepta/hsir.py), `hepta.hsir.scalar.v1` | Closed scalar compatibility view derived from the canonical semantic snapshot for the experimental CFG/SSA path | Cannot grant source semantics absent from the canonical snapshot; actual checked SSA operations can be explicitly imported |
| [`hia_core.py`](../hepta/hia_core.py) and [`executable_core.py`](../hepta/executable_core.py) | Historical source-authenticated scalar-SSA and structured executable envelopes | `from_scalar_core` and `from_executable_core` preserve their admission checks, translate their operations and reverify the resulting primitive v1; these old envelopes are not standalone wire aliases |
| [`resource_lowering.py`](../hepta/resource_lowering.py) and [`resource_ir.py`](../hepta/resource_ir.py) | Source-to-resource abstraction and an independent owner/loan CFG verifier; scalar values are abstracted | Resource graphs are not complete executable programs and are not accepted by `verify_core`; source backends use some verified type/layout metadata, without a source-refinement or scalar-behavior proof |
| [`owned_drop_plan.py`](../hepta/owned_drop_plan.py) | Derives finite child-destruction decisions from verified, source-derived Resource IR types | Partial Resource IR consumption by the source-owned LLVM emitter; its scalar expressions, CFG and allocation behavior still come from checked source |
| [`native_resource_gate.py`](../hepta/native_resource_gate.py) | Mandatory source-bound resource check for its historical scalar LLVM path | Retains its own source/profile gates; a Resource IR receipt cannot replace standalone validation |
| [`hmir.py`](../hepta/hmir.py), `hepta.hmir.cfg-ssa.v0` | Conservative scalar CFG/SSA pilot | Neither a borrow checker nor executable codegen input; distinct from the actual SSA import above |
| [`hia_schema.py`](../hepta/hia_schema.py), `verify_core`, direct VM and LLVM consumers | Versioned standalone operations, resource transitions and executable admission | No source is required after successful conversion; each consumer reverifies the exact program it uses |

Historical Rust reference, C emission, source LLVM, C/C++ retained-library
bridges, local stored-view and task/I/O composition paths keep their own
contracts and qualification evidence. A successful source-path test is not
evidence that its construct has a standalone encoding. The explicit
[local byte-view source profile](HIA_SOURCE_LOCAL_VIEWS.md) now reuses the
existing Resource IR admission and lowers its concrete values and lexical
loan transitions to primitive Core. Other stored-lifetime layouts and source
runtime task/I/O remain separate; source I/O support does not add I/O to the
cooperative task Core.
The local-view C/LLVM emitters also check layouts against verified Resource IR
types. These existing metadata and Drop-plan consumers must be preserved;
they do not turn the abstract resource graph into an alternative standalone
executable authority.

## Wire format and immutable identity

`hepta/hia_schema.py` is the shared version registry. A schema selects an
instruction grammar; it is never a safety receipt or permission to skip
verification. Primitive schemas remain exact, cumulative capabilities:

| Input schema | Additional capability | Executable identity |
| --- | --- | --- |
| `hepta.hia.program.v1` | Typed scalar SSA, owners, loans and byte access | Original v1 bytes |
| `hepta.hia.program.v2` | Bulk byte copy and fill | Original v2 bytes |
| `hepta.hia.program.v3` | Overlapping in-place byte movement | Original v3 bytes |
| `hepta.hia.program.v4` | Byte swap | Original v4 bytes |
| `hepta.hia.program.v5` | Copy with source and destination offsets | Original v5 bytes |
| `hepta.hia.program.v6` | Fill a checked subrange | Original v6 bytes |
| `hepta.hia.program.v7` | Runtime-sized linear chains of owned byte buffers | Original v7 bytes |
| `hepta.hia.program.v8` | Parameter-bound internal returned loans | Original v8 bytes |
| `hepta.hia.composite.v1` | Generic nominal products, enums, stored local loans and cooperative tasks over all v6 operations | Independently checked primitive v6 normalization |
| `hepta.hia.composite.v2` | The same nominal operations over v7, including primitive chain fields and task state | Independently checked primitive v7 normalization |
| `hepta.hia.composite.v3` | Explicit linear partial-record initialized-field states over the v2 capabilities | Independently checked primitive v7 normalization |

The registry deliberately distinguishes `CANONICAL_CORE_SCHEMA` (v6, the
existing composite-v1 normalization target) from `LATEST_CORE_SCHEMA` (v8).
`composite_core_schema(input_schema)` selects the exact target; no consumer
may replace that selection with an unconditional latest-version upgrade.
The registry's legacy singular `composite` entry describes v1; the full
`composite_versions` list describes all three versions. Primitive input retains
its declared version and canonical identity during ordinary verification.
Explicit `hia upgrade-v7` changes the schema only after checking the old and
new programs; it does not add operations or prove source/native equivalence.

Historical development also used the spelling `hepta.hia.program.v2` for a
nominal format. Ordinary loaders now interpret that spelling only as primitive
v2. They never guess a grammar from a `types` field. The explicit
`hia import-composite-v2` adapter checks the old nominal grammar and its old
instruction capability, then normalizes it to v6. An old nominal document
cannot smuggle a newer instruction through that adapter. Similarly, a Core
upgrade with the ambiguous legacy v2 spelling requires its explicit primitive
profile. Silent profile inference is forbidden. Despite its historical command
name, `import-composite-v2` is not the loader for the current
`hepta.hia.composite.v2` namespace: current composite v2 goes directly through
`verify`, `run`, `normalize` and `build`.

Programs use UTF-8 JSON. Whitespace and key order are accepted on input; the
verified snapshot canonicalizes keys and separators. Duplicate object keys,
nonfinite values, floating JSON numbers, invalid identifiers, unknown fields
and unsupported schemas reject. Limits include 8 MiB encoded input, nesting
depth 64, 262,144 structural nodes, 1,024 functions and 4,096 blocks per function.

The primitive top-level shape is:

```json
{"schema":"hepta.hia.program.v1","module":"example","functions":[]}
```

An optional `exports` list declares the exact public scalar entrypoints. It
