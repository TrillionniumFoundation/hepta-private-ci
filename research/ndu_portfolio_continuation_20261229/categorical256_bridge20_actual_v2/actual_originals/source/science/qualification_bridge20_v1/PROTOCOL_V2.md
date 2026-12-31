# Complete-byte bridge qualification: fixed protocol V2

Status: SOURCE_ONLY. This packet qualifies the integer probability bridge from the M9 candidate, not the M9 optimizer, HCSN natural performance, or a full feedback policy.

## Frozen candidate

- Repository: TrillionniumFoundation/hepta-private-ci.
- Candidate bridge blob: 727e4bca7d197a1a0bc148cc08e41ea8d9e689b1.
- Candidate bridge: 6277 bytes. The complete M9 source packet is 41bf1189c64ec35becf4eb6409dd5c17612a4471, generation 6e2aea74bd9626bbfc3e81141e424d96deaf630ad01f756bf40ce2ceba188cf4.
- It is the source of science_repo/categorical256_probability_bridge_v1.py. No candidate patch is made here. The M9 source peer must complete before actual qualification.
- Source transport must verify the bound files before running. The concrete runtime, executable, environment, outer supervision, and original retention are bound separately before actual execution.

## Fixed calls and reference order

Exactly 20 calls to quantize_words, in fixtures source order: eight positive complete 256-word rows and twelve specified refusals. No alternate cases, resampling, retries, or solver calls.

The positive rows exercise: unnormalized uniform mass; a one-hot row; the minimum subnormal; the normal/subnormal boundary; more than 1000 binary orders of magnitude; seven tied nonzero remainders; an exactly normalized unequal row; and a 256-entry subnormal ladder.

The refusal rows exercise: list axis, short axis, uppercase hexadecimal, NaN, negative zero, a value just above one, zero mass, a missing callback, a nonempty caller work dictionary, the first checkpoint, the last checkpoint after completed arithmetic, and an integer in the word axis.

The original case input, full result or error/traceback, mutable work dictionary, and callback entry count are written for every executed call. After all 20 case originals are sealed by size and SHA-256, the independent reference is imported. It uses struct binary64 unpack plus as_integer_ratio and Fraction, with standard sorting; it neither imports nor calls the candidate bridge. It verifies eight exact normalized and smoothed rows, all counts, all recorded output identities, exact probability errors, and fixed work bounds. Twelve refusal diagnostics read only sealed originals. All sealed originals are reread and verified before diagnostics.

The worst-case candidate bridge checkpoint count is exactly 289 for each completed row: first entry 1, 16 word-block entries, 16 division-block entries, 255 merge-block entries, and final entry 1. Case R11 injects a stop at entry 289 and must retain arithmetic_complete=true while returning no output. Arithmetic completion alone is not adoption or successful delivery.

The seven-way tie has nonzero positions 0,3,63,64,127,128,255 and four residual increments; the lower four positions must receive them. This exact tie result is derived from 15*2^20 modulo 7 being 4.

## Resource and retention bounds

- One isolated process, one CPU, no GPU, no neural fitting or inference, no P256 or implicit inverse invocation.
- Cooperative deadline: 15 seconds from the script start before the bulk of imports; no extension.
- Outer timeout: 30 seconds. Runtime must retain the original exit and all stdout/stderr, including failures. Graceful cleanup may follow that timeout but may not restart science.
- Address-space limit: 512 MiB where supported. A per-process address-space bound is not an aggregate cgroup guarantee; report the actual mechanism.
- Each written qualification artifact at most 512 KiB, cumulative qualification artifacts at most 4 MiB, maximum 64 files. The script accounts for its own writes; outer stdout/stderr and transport metadata need their separately declared retention limits.
- There are 44 normal artifact files: one input inventory, 20 case originals, one seal, 20 diagnostics, one summary, one terminal. A failure record may add one. This is a static bound, not a measured run.
- Never truncate an original to fit a declared scientific capacity. A failed write is a failure with retained original diagnostics and the outer process record, not a passing partial result.

The final exit status, the terminal record, and absence of a dominating FAILED.json are required together. A preceding SUMMARY.json that says finite_checks_passed is only a prefix observation. A final post-write deadline exception supersedes that prefix and is retained in FAILED.json; successful checking is not inferred from an earlier printed line.

## Acceptance and scope

All 20 fixed calls must have their original records. Every positive case must match the independently derived exact counts, sum to 2^24, have each count at least 4096, obey the exact infinity and L1 error bounds, retain source order and normalized source mass, preserve null natural/model-real error claims, and return DENY_ALL.

All twelve refusals must have the specified primary error type and no returned data. The nonempty work object stays unchanged; the first checkpoint precedes word admission; the final checkpoint preserves completed arithmetic but no handoff.

The work bounds of 256 admitted words, 256 exact divisions, eight merge passes, 2048 assignments, at most 1793 merge-pair decisions, 289 checkpoint entries, and recorded _bound input width at most 1100 bits are checked on every positive row. The 1793 count is not the number of all Python comparison primitives. maximum_integer_bits measures arguments actually observed by _bound, not every constructed integer; for example the uninstrumented common denominator 1<<1074 has 1075 bits. The complete arithmetic width bound is established separately by the following source argument. The width bound follows from Z_i<=2^1074, S<=256*2^1074, and numerator=4096*(3840*Z_i+S)<=2^1098, whose bit length is at most 1099.

No conclusion about learned probability calibration, text quality, multimodal alignment, throughput, native HIA execution, or global policy optimality follows from these finite cases. Acceptance closes this typed arithmetic bridge qualification only.

## V2 retention repair and preserved V1

The original six-file packet d1e226bcb0badce30fc5248dc1ae73263f1b9002 remains immutable. Candidate 727e4bca7d197a1a0bc148cc08e41ea8d9e689b1, the twenty fixtures, the eight-reference implementation, and their numerical thresholds are byte-identical. V2 changes only the qualification driver and this retention/accounting protocol. There are no additional candidate calls, reference rows, or injected cases.

R1: a pending candidate record is installed before the candidate entry and retains the input, full return/error, live work object and callback counter. The independent-diagnostic record is also held pending before its reference operation. A real RunDeadline immediately leaves the scientific loop; it is distinct from the two frozen InjectedCheckpointStop cases. During finite termination the pending record is written once if no actual write for that path has already been attempted. FAILED.json retains the complete pending object whether or not that separate write succeeds. A final post-write deadline failure still dominates a preceding success prefix. No candidate or reference work resumes during termination.

R2: write, flush, fsync and close use explicit first-error handling. A close error cannot replace an earlier I/O failure; secondary error details and an unrecorded-count flag are kept. Every attempted write reserves its complete intended size and one file slot before opening. Normal writes leave 512 KiB and one slot for FAILED.json, within the original 4 MiB/64-file total. Failed or partial writes keep their path, phase, intended identity, close status and observed prefix size when available. A prefix size is not a claim of final bytes; the outer supervisor's quiescent complete archive supplies those bytes. An attempted path is not reopened as a hidden transport retry.

The 15-second scientific clock and the original 30-second outer timeout remain unchanged. Pending-original and failure writes use the finite remaining outer termination window; they do not restart the scientific clock. Normal artifact count remains44; failure may add FAILED.json. Any capacity, partial-file, deadline, diagnostic or close failure exits nonzero. The actual complete archive and external process exit remain authoritative.
