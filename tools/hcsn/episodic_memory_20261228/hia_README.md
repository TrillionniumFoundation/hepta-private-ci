# HIA exact memory selection, 2026-12-28

This component executes a real HIA scalar kernel to choose a memory weight row.
`hia_query.query_hia` first calls the ordinary `memory.query` for source frontier,
scope, expiry, revocation and conflict validation. A Hit then passes actual K/V
weights through `NativeMatcher.select`. The native return is a row token, and
that token chooses the actual V row returned to the stem. The bridge compares
the result with the independent Python query and refuses a disagreement.

## Explicit numeric profile

- Every key has exactly 32 real coordinates, each exactly -1 or +1. Bit i is 1
  exactly when coordinate i is +1. This is a lossless u32 representation, not a
  similarity embedding or a quantization of arbitrary F32 keys.
- Every V row has 32 signed Q24 integers in [-16777216, 16777216]. The bridge
  accepts F32 values only when multiplication by 2^24 is exactly integral.
  Unsupported keys or values return `UnsupportedProfile` with no value.
- Scope and source strings receive separate deterministic, collision-free local
  u32 IDs by sorting the unique names in this immutable bank. A packed context
  is `(scope << 32) | source`. These handles are not identity authentication;
  source revision/digest and lifecycle validation remain the caller's job.
- The bank contains at most 4096 rows. A budget smaller than the full bank
  returns `BudgetExceeded`; a partial scan never selects a value.

`memory_match(qkey, rkey, qcontext, rcontext, row, budget)` has six u64 inputs.
It returns `row` only if both keys fit u32, keys and contexts are equal,
`0 < row <= 4096`, and `row <= budget <= 4096`; otherwise it returns zero.
The 19 Core operations are constants, comparisons, Boolean conjunctions and a
select. There are no multiplication/division, borrowed buffers, or foreign calls
in the Core function. An inactive row is passed as token zero.

The first scan compares key and scope with source bits zero, so duplicate active
keys are rejected even across sources. The unique surviving row then passes the
real source-handle native comparison. Its returned index selects V in the host.
Vector V loading and Q24-to-F32 conversion remain host operations; neither the
large GPU model nor the complete memory lifecycle is claimed to be HIA code.

## Observed qualification

| Item | Result |
| --- | --- |
| Isolated x230 context | `ctx-3731698cce544154a39539c66c0868a7` |
| Canonical Core SHA-256 | `39fef432016f2e23d2220681e7bdef1870a5d254d2732a0658e2e4f6b7e34bfe` |
| Native shared ELF SHA-256 | `e3d19b028eb8b806f16107241c8dec2dbba2cd718ba3db036e5f0d26108985e8` |
| Direct backend | HIA direct x86-64, 824 text bytes; 13720-byte shared ELF |
| Native production | No LLVM, C codegen, or external assembler; GNU ld links the emitted object |
| Core admission | proved for the exact retained Core |
| Encoding check | proved for the exact retained object and final ELF |
| Independent lowering refinement | proved within `hia.agent.safe-core.scalar-supplied-elf.x86_64.v1` |
| x230 evaluate job | `1a2be997866-49c7-d256`, exit 0, complete/durable output |
| Workload | 77 boundary and single-bit cases, complete |
| Local native selector qualification | 977 actual ELF calls; all 10 grouped checks passed |
| MemoryBank bridge qualification | 4 actual ELF calls; CPU V edit reaches the returned immutable F32 value |

The independent refinement check covers all-input return/abort consistency,
modeled memory bounds, saved SysV state and termination for this single unsigned
scalar function. It retains explicit caller, loader, checker-model and solver
assumptions; it is not a proof of the Python wrapper or of the whole HIA language.
The check does not close the older renewal kernel's checked-multiply/divide proof
gap: this separate matching kernel uses operations inside the supported profile.

The native evaluation uses the same artifact as baseline and candidate. Its
reported outcome is `unchanged`; it is functional qualification, with no speedup
or net optimization benefit claim. External model/discovery costs remain unknown
in the retained cost policy. No HIA slot was adopted or rolled back.

## Reproduce the retained ELF tests

From the repository root, choose new journal filenames:

```sh
python -m tools.hcsn.episodic_memory_20261228.hia_qualify --journal /tmp/hia-memory-new.jsonl
python -m tools.hcsn.episodic_memory_20261228.hia_bridge_qualify --journal /tmp/hia-bridge-new.jsonl
```

Each request and actual native return is flushed and fsynced before a value is
accepted. These are single-thread research callers, not an Agentd provider.
The bridge rejects Stale, Miss, Expired, Revoked, Conflict, budget exhaustion,
nonbinary keys, and values outside the exact Q24 profile before any stem call.
The GPU adapter is integrated separately and must gate on `status == "Hit"`.

`hia_memory.core.json` is the exact authored Core input used for compilation;
the candidate SHA above is its admitted canonical form. `hia_memory.hepta` is a
readable assembly transcription, not a separately compiled candidate.

Raw H tool requests/responses, complete build/evaluation receipts, native return
journals and qualification summaries are retained under the session scratch
directory `research/hia_memory_x230`. The original failed bridge test journal is
preserved: its test called keyword-only `revoke` with a positional argument;
the corrected test uses a separate v2 journal. That error did not relaunch or
modify the x230 native evaluation. The full cost ledger remains retained by its
issued artifact reference; no claim relies on an incompletely copied local page.
