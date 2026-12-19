# Rational-odds ordinary native verification — frozen candidate

## 1. Scope and identity

This is a new engineering cohort in `bounded_odds_selector/rational_v1/native_verification/`. It verifies the two exact ratios 20085/1000 and 20086/1000. The earlier R20/R21 sources, oracle, results, workflow and running/finished job identities remain separate. Equal totals of 830 native and 830 VM calls do not make the two cohorts interchangeable.

The new verifier is `verify_rational_native_selector.py`, blob `3cd3cb5f164f874353d55e78fa98ab8249f01dde`, 21417 bytes, SHA256 `cc6834cdeb253470d24539ebab0d1388b47ae4439e5aa061153188b79d5103b7`. It adapts the ordinary route of `cc91156ca94216f4d0710a1abcc843d9ccdf6987`; no compiler, interpreter, emitter or linker implementation is changed.

Six exact input files are required:

| Logical file | Git blob | Bytes |
|---|---|---:|
| upstream_bundle.json | 6eeec3d60281c507b3676241b2682a7367f70e41 | 780259 |
| rational_odds_oracle.py | e335a8eed002888d9738c77beadea55c263623a6 | 6430 |
| bounded_odds_r20085_b1000.hia | 646831e46590d1f0227797e5baaa204a7b9b0724 | 9721 |
| bounded_odds_r20085_b1000.core.json | e7f4d4500d03a5e6a217069542437dadcb397f43 | 61089 |
| bounded_odds_r20086_b1000.hia | 8b791f795741f50a4e36a4d1d761c2053df18abe | 9721 |
| bounded_odds_r20086_b1000.core.json | 2f6d7473d723f0fbac49021face737df4386b767 | 61089 |

The verifier embeds bytes/SHA256/Git-blob checks for all six. The unchanged bundle pins 56 upstream files / 736960 bytes at Hepta commit `dc7c2d68440cc030426054e19665b6f20a85290a`, tree `4d61e95c141b8bfe27dc668a64954e0be8e26a41`. Bundle SHA256 is `a3480590f3461fda3e5aa48bf49a6026f620ce8b0a17e39b9dbbab7e350f836a`. Its same-byte import finder rejects any Hepta module outside that closure.

## 2. Exact ABI, actual path and prospective checks

For each numerator a in (20085, 20086), the exported function is `bounded_odds_r{a}_b1000`. It has six u64 arguments (q0, q1, q2, q3, q4, legal_mask), one u64 return and no effects. The Core module is `ndu_local_odds_r{a}_b1000_pack22_v1`. All five q words, including inactive actions, must be <=65535; a legal mask is 1..31. Invalid u64-domain calls return zero. Malformed host values are rejected before FFI or VM conversion.

The packed result is N*2^22 + D*2^5 + high_mask; D occupies 17 bits and high_mask occupies 5 bits. N=1000*sum(q_legal)+(a-1000)*sum(q_high) and D=1000*K+(a-1000)*k. The stable optimum uses minimum objective, then minimum k, then stable (q, action-index) order. k=0 is the scaled uniform representation, not the old unscaled R20/R21 encoding.

Invoke the real assembly frontend and separately verify the pinned Core JSON, then require equal canonical bytes. Require one function/block with 173 operations. Invoke the ordinary default direct emitter, then `compile_program_machine(kind="shared", linker="/usr/bin/ld", timeout_seconds=min(15,remaining), parent_death_guard=True)`. Preserve canonical Core, object, ELF, actual build receipt, linker executable identity/version and command logs. Load the ELF with RTLD_NOW|RTLD_LOCAL only after bytes/hash match its actual receipt.

The expected internal native frame is 1536 bytes. This is derived from frozen `hepta/hia_program_native.py` blob `21d8e71df98315ed5a9e33170db78ba23dbb6eed`: 8 saved-pointer bytes plus 179 scalar/bool definition slots, 6 edge slots, one call slot, one result slot and four temporary slots, each 8 bytes, already aligned to 16. The generated image must report that frame. The separate six-argument C wrapper has its own upstream ABI frame; 1536 is not a bound on all process stack usage.

The real VM uses max_steps=175, max_heap_bytes=0 and max_call_depth=1. Frozen `hia_program_runtime.py` blob `fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4` charges one invocation tick, one per operation and one return tick, so 1+173+1=175. Each actual VM result must report returned/175/64-bit and zero resource counters. These are prospective assertions; static derivation is not an executed result.

## 3. Fixed new cohort and independent oracle

Do not regenerate a different cohort or add native calls. The unchanged new oracle enumerates all 2^K weight corners with Fraction and canonical tie-breaking, independently of the selector sorting/prefix implementation. Its `frozen_cases(a)` gives 415 cases per ratio: 248 mask/pattern combinations, 120 distinct permutations, 12 three-action exact-ratio ties and 35 invalid u64-domain inputs. That is 380 valid and 35 invalid per variant.

Within the 248 pattern cases, mask31/pattern6 supplies an additional five-action nonuniform tie; mask31/pattern7 supplies the required k=2 odd word above 2^53. Therefore each variant must complete 13 ratio-tie checks, 14 required high-count checks and one large-odd-word check. Across both variants: 830 native calls, 830 VM calls, 760 valid, 70 invalid, 26 ratio ties, 28 required high-count cases and two large-odd witnesses. The 20086 witness is independently fixed as 11866679429895299.

Fifteen malformed-host checks use the oracle's strict `host_words`: negative, >u64, bool, float, text and None, each once in q and mask; plus short, long and iterator q containers. They do not enter either engine. The native entry and VM receive exactly the same captured six Python integers. Each call is made once; attempted and returned calls are recorded separately.

## 4. Lossless words and failure evidence

ctypes declares every argument and result as c_uint64. Its returned value must already be a built-in Python int in [0,2^64); no int(float(...)) repair is permitted. The VM result must independently be a built-in int in the same range, and complete native/VM words must agree before oracle acceptance.

Every case's q values, mask, variant numerator/base, native word, VM integers and exact-oracle integers are converted directly from Python int to canonical decimal strings before JSON serialization. Never route a word through a JavaScript Number, JSON numeric literal, floating tensor or formatted decimal approximation. The outer report may retain small counters, byte counts and resource durations as ordinary JSON numbers; they are not ABI words.

Each returned native word also passes the frozen `wire_record` / `parse_wire_word` round trip: all six inputs, ratio, base and result must recover exactly. Large odd witnesses must remain odd after fullword comparison and transport. This is checked on the existing cases, not a second cohort.

Each case row has a complete flag and is written in a finally block. A comparison failure retains whatever original arguments/native result/VM result have actually returned, plus its error. It does not fabricate an oracle result, remaining calls or a completed row. Abrupt process termination may leave only a successful prefix or a partial final line. Call counters, a prefix file or build success alone do not establish the cohort passed.

## 5. Preserved bounded execution contract

A separate reviewed supervisor must be adapted to this new schema and file closure before any execution. The old supervisor must not be pointed at these files unchanged. The intended parent/phase design remains that of `232a08e3e18d94b13d2de16a1e7972b8d63acdd1` and frozen phase `b6e6ffa8e1fad77d9f23b217582d38409198567e`.

Use Ubuntu24.04/Linux x86-64 LP64 little-endian, CPython3.12.16 -I -B, optimize=0, one allowed CPU and nice15. Parent and child set/check AS256MiB, CPU20/21 seconds, CORE0 and FSIZE8MiB. Aggregate observed parent plus reaped descendants CPU must also be <=20 seconds. AS is not an RSS/cgroup claim. No Python package installation is needed.

Keep the 60-second parent whole-phase window from before source reads through final inventory, receipt and stdout. The child gets only remaining duration; three finalization seconds are reserved inside the same 60 seconds. Shared failure cleanup remains <=2 seconds, with observed lateness failing. Keep parent-death protection before child exec and the frozen upstream linker guardian. A normal outer90-second launcher does not enlarge this gate.

Keep the successful all-owned-file envelope8MiB, source input total2MiB, case JSONL2MiB, verifier JSON2MiB, stdout/stderr256KiB each. Reserve 2*256KiB within8MiB for final inventory/receipt. Snapshots, extracted upstream, canonical files, object/ELF, case rows and failure artifacts count. This is successful-artifact accounting plus per-file limits, not an aggregate filesystem quota. Failure partials remain retained. Directories must have stable exclusive ownership; pathname checks are not a hostile concurrent-parent-symlink proof.

The output schema is `ndu-hia-rational-odds-native-verification-v1`. Parent acceptance must check the two numerator strings, 1000 denominator, all counts above, source_before==source_after, expected 175 VM ticks, raw 830 unique complete rows and decimal-string fullword agreement. It must not reuse the old 172-tick, 12-tie or numeric-word validation predicates. Actual file inventory, child terminal/group evidence, resource observations and late-publication rejection remain required.

## 6. Claims and integration boundary

This candidate adds no trigger and performs no execution. Root must first publish all reviewed source/protocol/supervisor/CI pins and then authorize one new trigger. Do not overwrite or retry the earlier R20/R21 task. Any later format phase must use the actual repository just entry with exact pins and preserve all scientific/upstream bytes; no format result is claimed here.

A successful future run would establish this finite source/VM/native comparison on the ordinary hosted backend. The 173-operation programs remain outside the independent <=64-operation SafeCore profile; it is neither invoked nor widened. No all-u64 machine proof, compiler self-hosting, runtime adoption, quantizer/producer validation, actor trajectory, model, RNG, training, 16-prompt integration, shared85 policy implementability or global Bellman optimality is claimed.

The math roles stay distinct: 20085/1000 gives the local partition upper relaxation, 20086/1000 the lower relaxation. Input q/scale/provenance/complete legal-action coverage remain caller conditions. No automatic bounds-valid or scientific-acceptance flag is introduced.
