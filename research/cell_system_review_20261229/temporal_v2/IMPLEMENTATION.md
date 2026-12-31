# TemporalTrace V2 candidate

## Status and scope

Implemented in `/home/agent/hepta-temporal-v2-82bfb0d6061d` from
`c45529d036ed800051288011535f3da3fa7ae3e2`. This is a separate post-B candidate.

Eight Rust files: five additions and three bounded integrations, **+1079/-3
(1082 changed lines)**. The new production module has 285 lines. All edits use
`apply_patch`. No Rust commands, tests, fix, fmt, commit or push were run here.
The root/ROG workspaces were not modified.

V1 numerical code, formulas, config/checkpoint domains and original tests remain
byte-identical to c455. CJ03 owner, codec, witness and recovery code are unchanged.
Only exports, the explicit mixed variant and a parent test mount change existing
files. No Cargo dependencies or repository rules change.

## Numerical contract

- Inputs remain bounded Q24 integers: `|drive| <= H = 2^27`.
- Authoritative state is `Vec<i128>` in Q61 units, with `F = 2^37` and
  `|X| <= H*F = 2^64`. A new lineage starts at `drive * F`.
- The read-only Q24 projection is `X / F`, toward zero. It is never used as the
  stored state for the next transition.
- For scaled drive `D`, compute `s = tau + dt` and `n = tau*(X-D)` after
  widening clocks to i128. Let `q=n/s`, `r=n%s`, `b=D+q`.
  Return `b-1` if `b>0 && r<0`, `b+1` if `b<0 && r>0`, else `b`.
  This equals toward-zero rounding of the complete implicit-Euler average.
- Validated operands give `|tau*(X-D)| < 2^102` and `0 < tau+dt < 2^65`.
  The implementation never computes the potentially overflowing `dt*D`.
  Convexity and integer endpoints preserve the state bound.

For identical initialization, input drives and time steps, compare only with
**unquantized implicit Euler**, not a continuous-time solution or a different
closed-loop input sequence. With `dt >= 1`, `tau <= T = 86400000000`,
the internal error satisfies
`e_n = a_n*e_(n-1) + eta_n`, `a_n <= T/(T+1)`, `|eta_n| < 1/F`,
and `e_0=0`. Thus:

- Internal state error is at most `(T+1)/F = 0.628642737872724` Q24 LSB.
- Output projection adds less than one LSB: total error is **<1.629 Q24 LSB**.
- One Q24 LSB means integer value 1, or real value `2^-24`.

This does **not** make the quantized map strictly contractive or give it a unique
attractor. At constant one-LSB drive, `tau=T, dt=1`, both `X=F` and
`X=F-T` are fixed states; the latter still projects to zero.

## Identity, encoding and API

Config/checkpoint hash domains end in `.v2`. Config bytes include the fixed
extra precision 37 as a u64. Checkpoint hashes include the complete authoritative
state, each coordinate encoded as **16-byte signed big endian**, plus the
existing config/scope/objective/body/predecessor/input and sequence/clock/length
bindings. There is no conversion from a V1 checkpoint.

`bounded_encoded_bytes()` follows the existing logical payload convention:
`7*32 + 3*8 + 16*width = 248 + 16*width`, at most **4344 bytes**.
The domain-separated digest preimage is at most **4351 bytes**. Neither figure
claims a total allocation/resident-memory bound.

The user-requested extension adds `TemporalV2` to `CellMixedKernelV1` and
`CellMixedCheckpointV1`; `Temporal` keeps its V1 meaning. Mismatched checkpoint
variants are refused in both frontier validation and stepping; both Temporal
variants refuse sparse checkpoint conversion. New definitions opt into V2
explicitly, with the matching native-config digest/schema/bundle. Old journal
headers cannot be silently rebound.

Adding a variant to these public exhaustive Rust enums can require downstream
match arms to be updated. The root must compile direct consumers; source
compatibility is not claimed merely because V1 numerical bytes are preserved.

## Reviewable stages

These are dependency-coherent review groups; intermediate trees have not been
compiled separately.

| Stage | Contents | Changed lines |
|---|---|---:|
| C0 | V2 kernel, pure tests, independent oracle vectors, lib exports | 595 |
| C1 | Real typed/role owner tests and parent mount, excluding the final mixed child mount | 197 |
| C2 | Explicit mixed variant, mixed owner/mismatch tests, mixed child mount | 290 |

C1 consists of `cell_temporal_v2_journal_tests.rs` without its final three-line
mixed-module mount, plus the parent mount. C2 adds that mount and its referenced
file. No test bodies are removed to reduce review size.

## Preserved regressions and oracle provenance

There are **13 newly authored test functions, not 13 reported passes**:

- V1 remains zero for tau=T/dt=1/drive=1<<24; V2 retains fractional state and has
  positive Q24 output after 8192 steps. Independent direct-numerator Python
  recursion gives raw state `218628063403` and projected value `1`.
- 52 signed/extreme-clock oracle vectors cover both remainder corrections,
  zero base, signed endpoints and a denominator beyond u64::MAX.
- Independent Python canonical-byte goldens cover config and positive/negative
  full i128 checkpoint encodings.
- Forged low bits with unchanged Q24 projection, changed config/lineage/clock,
  wrong widths and out-of-bound states are rejected.
- Maximum-width state accounting and the remaining non-unique fixed points are
  explicit regression cases.
- Real journal commit/reopen retains fractional state and matches an
  uninterrupted owner, including the next complete checkpoint/receipt.
- A V1 journal refuses V2 reopening even when other declared schema/bundle/
  numeric parameters agree, and retains both original journal and witness bytes.
- Role-bound V2 and Sparse/V1/V2 mixed owner histories reopen without model
  reissue; all six cross-kind substitutions are refused.

The numerical vector oracle uses Python arbitrary-precision direct numerators:

```python
numerator = tau * old + dt * (drive_q24 * (1 << 37))
denominator = tau + dt
magnitude = abs(numerator) // denominator
expected = -magnitude if numerator < 0 else magnitude
```

It does not copy the production quotient/remainder algorithm. Values are embedded
in a Rust test file, so there is no compile-time external fixture or build-system
data dependency. Generating/checking these reference literals is not executing
the Rust tests. Model ports in the durable tests are fixtures; journal files and
independent witness stores are real.

## Validation handoff and source freeze

Completed here: static write-scope check, mounted-file resolution, V1 baseline
byte checks, reference-vector literal integrity, source hashes and
`git diff --check`. No Rust build/test result is claimed or inherited from B.

The root owns first neuron tests and direct-consumer compilation on ROG, followed
by required scoped fix and fmt. Source corrections or formatting invalidate the
following pre-test/pre-fmt identity.

Source bundle SHA-256:

`cb62c2428fe6b7d45bd618f0d56e4ddf1d689a5f52552e84afdd51f351b3113c`

Canonicalization: sort the eight relative source paths lexicographically; hash
the UTF-8 concatenation of `path + NUL + lowercase_file_sha256 + LF`.
This excludes this document.

All following files are under `codex-rs/hepta-neuron/src/`.

| File | Added/deleted | Lines before fmt | SHA-256 |
|---|---:|---:|---|
| `temporal_trace_v2.rs` | +285/-0 | 285 | `1f9e5cd1652931b31c62fbfaa0e5df46916ae00880ce8270b44874ef12a21d42` |
| `lib.rs` | +3/-0 | 475 | `0377856e0e5917505435d1a1773da07ab544f8339a2dbbc5ccd4e06d4d3d599a` |
| `cell_mixed.rs` | +33/-3 | 197 | `e380d42efcd0152263ea7068f1fb961e4063485e4c312e2b457be8ce0f16d86e` |
| `temporal_trace_v2_tests.rs` | +231/-0 | 231 | `7424ffc5c7616c3f646a0fb05072f1786b223ba87b54f29de32592c0017712fd` |
| `temporal_trace_v2_oracle_tests.rs` | +76/-0 | 76 | `9d374d241039c1a92d8149e6cb73c0faa5bfb45b237fd25f969113a7b822d581` |
| `cell_temporal_v2_journal_tests.rs` | +197/-0 | 197 | `dbb26e5fd0bf096f22b40459b6f75cbff8f2bdff9ea35a0f126de0c9e1e3d2dd` |
| `cell_temporal_journal_tests.rs` | +3/-0 | 474 | `b8f5015dcc8023e42849d758d21353fe636c3e2aa3a5d8817a0673d8a39dc197` |
| `cell_temporal_v2_mixed_tests.rs` | +251/-0 | 251 | `6703fe885473bf1c118f2691a9c18083f92d389087dc7132c6586fc006d1042d` |
