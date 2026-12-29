# Native stable phi and renewal divided difference

This module adds bounded integer-native phi1(-x) and an exponential divided
difference to the existing HIA exponential primitive. It closes the near-equal-rate
arithmetic gap within the declared Q24/Q30 domain and connects actual native
returns to the retained HCSN renewal ELF. It does not replace the floating
training profile or establish end-to-end native learning.

## Contract and proof

For x,a,b in [0,16], with exact Q24 inputs:

| Native export | Enclosed real function | Uniform Q30 width |
| --- | --- | ---: |
| `hcsn_exp_neg_q24_bounds_q30` | exp(-x), reused unchanged | 191 |
| `hcsn_phi1_neg_q24_bounds_q30` | (1-exp(-x))/x, continuous value 1 at zero | 102 |
| `hcsn_exp_divdiff_q24_bounds_q30` | integral from 0 to 1 of exp(-(1-t)a-tb) dt | 294 |

The high 32 bits contain the lower endpoint and the low 32 bits the upper.
`THEORY.md` proves real truncation, directed rounding, u64 range safety, the
exact diagonal identity, input quantization allowance, and a uniform renewal
state-error bound of `434125/(12*2^30)`, about `3.3693e-5`. Either ordering of
a and b is supported. The kernel never subtracts nearly equal exponential
values or divides by a small rate gap.

## Observed qualification

Evidence is under
`research/cell_rsi_audit_20261228/native_phi/public/`.
`PUBLIC_MANIFEST.json` identifies every original byte sequence, public
projection, compression and chunk. Account paths become placeholders;
original and projected digests are separately recorded.

| Check | Observed result |
| --- | ---: |
| New ELF entry returns, including bridge preparation | 8,849 |
| Existing renewal ELF entry returns | 384 |
| Total retained successful native entry returns | 9,233 |
| Invalid native entries in isolated children | 6, all SIGABRT |
| Exact rational enclosure certificates | 66 |
| Phi maximum width across all returns | 81 Q30 words |
| D maximum width in the isolated grid | 182 Q30 words |
| D maximum width including bridge calls | 186 Q30 words |
| Reused exp maximum width across all returns | 123 Q30 words |
| Largest isolated-grid midpoint absolute error | 3.986901540063803e-8 |
| Actual recurrence trajectories | 3 x 64 state pairs |
| Largest recurrence error | 8.959172903279813e-7 |
| Largest trajectory-specific propagated bound | 1.0632400110491565e-5 |
| Full qualification process wall time | 4.836193924000327 s |
| Child CPU time, including subprocesses | 4.773562 s |
| Mismatches, failed checks, forced timeouts | 0 |

`qualification_1/qualification/QUALIFICATION.json` has `max_widths` for its
isolated `OBSERVATIONS` grid only. The separate `ALL_NATIVE_WIDTHS.json`
replays the complete saved journal without native execution and records the
broader maximum of 186. The theoretical bound remains 294.

Checks cover both argument orderings, every sampled diagonal, one-word and
two-word rate gaps, zero, domain boundaries and seeded inputs. All rows remain
available. Time includes Python oracles, 80-digit references, rational
certificates, process startup and fsynced logs; it is not pure operator time.

## Actual HIA and Python responsibilities

`core.py` reuses the unchanged exp Core generator and emits phi/D Core.
`build.py` verifies clean compiler commit
`321daf28ef230a532f0f382469a9f6fc4f4fa249`, checks implementation digest
`929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`, retains
compiler source hashes, and uses that HIA direct x86-64 emitter plus GNU ld.
The compiler driver is Python; emitted exp/phi/D arithmetic is machine code.

The resulting `PHI.so` is 26,216 bytes with SHA-256
`94c4e1eacb98f6313dc9f16b5f0792dfec1ed5fb038c13078c62cbb053d25488`.
Exact ELF, object, text and source/canonical Core are under
`public/build_attempts/native_phi_stage2/build/`. The build receipt is a
disclosed path projection. Binary and Core files retain their original bytes.
The original renewal ELF remains pinned to
`2f2ee4cbc8bb4f4cd9b1c4589057ca07f61b5c16e79a02ab7efc84ddd642e028`.

`bridge.py` uses actual new HIA exp/D returns and exact Python Fraction interval
assembly to produce conservative Q24 coefficients. The old HIA affine exports
advance both states, and each returned state feeds the next step. Channel
preparation, coefficient assembly, checking and orchestration remain Python.
Matrix products, normalization, parameter gradients and optimizer updates are
outside this result. No production slot or generation is changed. The selected
generic machine refinement profiles do not cover this entire program; passing
finite checks do not establish an all-input x86 refinement proof.

## Failed attempt retained

The first build was rejected by HIA Core admission because SSA names were reused
across blocks: `E_HIA_SSA`. It took 0.3155702321091667 seconds and executed no
native target. Source, rejected Core and complete process logs are under
`public/build_attempts/native_phi_stage1/`. Block-specific prefixes fixed the
generator. The second build passed in 0.4657136700116098 seconds. Neither attempt
was discarded or relabeled as success.

## Reproduction

On Linux x86-64, with Python 3.12 and mpmath 1.3.0, use a new evidence directory:

```bash
python3 -B tools/hcsn/native_phi_20261228/run.py \
  --native research/cell_rsi_audit_20261228/native_phi/public/build_attempts/native_phi_stage2/build/PHI.so \
  --out /tmp/hepta-native-phi-replay
```

The runner checks ELF/generator identity against the build receipt, enforces CPU,
wall, memory and file limits, and preserves partial journals on failure. To rebuild,
use `build.py --compiler-root PATH --out NEW_DIRECTORY` with the exact clean
compiler commit. A changed compiler is a different qualification target.

`package_public.py` creates the bounded publication projection without modifying
original evidence. Reconstruct a logical file by concatenating its manifest
`parts` in order, applying gzip decompression when `encoding` is `gzip`, and
checking `public.sha256`. Compression removes no observations or return rows.
The original local build archive and unprojected directories are excluded from
publication. This reconstruction example reads a journal without native calls:

```python
import gzip, hashlib, json
from pathlib import Path
root = Path('research/cell_rsi_audit_20261228/native_phi/public')
manifest = json.loads((root/'PUBLIC_MANIFEST.json').read_bytes())
name = 'qualification_1/qualification/NATIVE_RETURNS.jsonl'
record = next(x for x in manifest['files'] if x['logical_path'] == name)
raw = b''.join((root/p['path']).read_bytes() for p in record['parts'])
if record['encoding'] == 'gzip':
    raw = gzip.decompress(raw)
assert hashlib.sha256(raw).hexdigest() == record['public']['sha256']
```
