# Intuition canonical encoding: candidate scope

This change moves the canonical candidate, request and receipt **encoding** on
the existing `hia-native` production paths into `intuition_encoding.hepta`.
It does not migrate the whole Intuition owner. Standard SHA-256, scoring and
profile commitments outside these functions, RNG ownership, artifact admission,
authority and persistent writers remain at their existing boundaries.

The frozen semantic source is commit
`f7134ce85523c2b7839941c9b14e3e6b90d2640f`, tree
`561ae488f54ecaa2bbb91cb9f324cd6b37eabecf`. The original default Rust paths remain
available under their existing feature selection. A failed native call or reply
admission never executes a Rust replacement encoder.

## Production routes

- `calibrated.rs`: candidate set/order and historical V1 receipt digests.
- `calibrated_binding.rs`: canonical request digest and V2 receipt wrapper.
- `qualified.rs`: V3 receipt wrapper, with the original profile/risk checks.
- `production_native.rs`: the actual historical V1/V2/V3 reconstruction used by
  the production decision path.
- `production.rs`: the V4 production receipt preimage after its original bounded
  request, profile, assignment and scoring admission.

`codex-hepta-intuition/hia-native` enables the bridge feature
`codex-utils-hia-native/intuition-encoding`. Its build script links the actual
current module, and the owner adapter calls the borrowed-buffer ABI. The current
module-role manifest includes the real Intuition, Intelligence and Agentd routes;
it does not declare those owners completely migrated.

## Original input domains

| Input | Preserved domain |
| --- | --- |
| Candidate set/order and canonical request | Original 1–128 candidate count |
| Stable ID | 1–128 bytes, original ASCII alphanumeric or `. _ - :` grammar |
| Utility | Every original `i64` bit pattern |
| Probability | Original inclusive `0..=2^32` raw range |
| Generation and sequence | Full `u64`, including zero |
| Encoded ppm and metadata counts | Full `u32`; encoding adds no quality validation |
| Historical receipt propensity list | Empty, duplicate, unnormalised and over-128 lists remain valid; only the original `u32::try_from(len)` limit applies |
| Order | Supplied candidate and propensity order, without sorting or deduplication |

The receipt helper does not consult `request.candidates`, require a nonempty
list, align IDs to candidates, or enforce a probability sum. Its new transport
must not import decision-time requirements into historical digest replay.

V4 production entry points retain their original bounded request admission.
The frozen V4 statement block is also exercised with larger synthetic lists to
check chunk continuity; this is not a claim that the public production entry
accepts a larger candidate request.

## HIA and host responsibilities

The host transports raw fields in a separately framed little-endian schema.
It does not assemble a canonical preimage. HIA writes the exact domain string,
field order, ID length prefixes, big-endian scalar representation, variant
codes and the original terminal NUL where present. Candidate-set nesting uses
the digest of the actual HIA-produced candidate preimage.

The typed host decoder only reads and rejects. It compares the complete reply
header, source echo, cursor progression, every canonical field and domain, and
the unchanged output tail. It writes no replacement canonical bytes. Only the
admitted native payload reaches the existing `Digest32` or streaming
`Digest32Builder`, both backed by the standard hash implementation.

Candidate-count errors retain their original public error value. For receipt
length overflow the original `Arithmetic` result is preserved. The ID and typed
probability constructors already constrain their values; no new semantic
validation of artifact windows, digests, probabilities or candidate identity is
introduced by the encoder.

## Buffer and streaming contract

`intuition_encoding.buffer_contract.json` records all nine operations and field
offsets. The common input header contains schema, operation, total and cursor.
The reply contains an eight-word header, a byte-identical complete input echo,
and the HIA-produced canonical fragment. Workspace is empty.

Receipts are encoded as one prefix, 0 or more chunks of up to 1,024 raw items,
and one probability tail. The original total remains a `u32` across all chunks.
The host hash state spans those fragments without inserting any chunk framing.
V1 includes its original total-count prefix. V4 deliberately has no count prefix.

The largest input is 147,488 bytes and the largest reply is 290,912 bytes, below
the existing 1 MiB buffer bound. Each chunk carries its full original ID and
probability values. Full `u32::MAX` cursor/total coordinates are representable;
qualification records separately that it does not allocate a four-billion-item
list.

Structural, tag, padding, ID, typed-scalar and cursor checks precede output
capacity checks. HIA performs a sizing pass before the first write. Rejected
calls preserve source, workspace, output and surrounding canaries. A valid
source with insufficient output returns the existing short-buffer status.

## Frozen comparison authority

`tests/fixtures/intuition_encoding/manifest.json` binds ten exact original
functions, four complete original value-type files, the original candidate
bound, standard digest methods and the exact V2/V3/V4 receipt statement blocks.
Each extracted span is checked against its complete original source and Git
blob. Expression wrappers are declared separately from the retained statements.
The original files and historical manifests are not relabelled as new results.

The independent Rust driver compiles those exact snippets. Its hash observer
records the input to the real `sha2::Sha256` call and returns that library's
actual digest. This exposes the original preimage without a Python or HIA
reference encoder. Request candidate-set digests are bound by the original Rust
function before comparing request encodings.

The standard library dependency project uses exact package versions and
checksums selected from the full frozen f713 `Cargo.lock`, SHA-256
`fcd12a45523ed451a8d7232f6f07efa3ea88c1fe0364e9870c2a903780c906dd`.
In particular this lock contains libc 0.2.192; the older request-admission
oracle's libc 0.2.186 is not silently reused. Registry archives, extracted
members, offline resolution and actual compiled dependency artifacts are bound.

The new independent corpus contains 962 complete original cases and
29,080,632 input bytes, SHA-256
`9afb16ad7f4de8fefcbba3ce78b5e65e85c3cddc9eac357d76ff888903f107ab`.
It covers all nine operations, both assignments, all disposition/risk variants,
wide integer boundaries, ID bounds, chunk boundaries and complete 65,536-item
lists. Both actual Rust optimization/overflow profiles must agree on every
preimage and digest. These are authored cases, not historical passing results.

The raw gate checks both native exports, complete bytes, malformed protocol
inputs, refusal-before-capacity order, input/canary preservation and concurrent
calls. It reuses the existing guarded ABI probe. Its compact transcript records
per-call lengths and SHA-256 while the full bound input and original expected
preimages remain in binary evidence files. No guard assertion is removed.

## Required execution after source freeze

This document and the recoverable draft commit are not qualification receipts.
On the allocated stable Linux host, the execution plan is:

1. Verify the actual source commit/tree, complete file bytes/modes, compiler dc7
   identity and its true shallow boundary. Use independent source, output and
   target directories; record the real Rust, LLVM, GLIBC and linker inputs.
2. Run the unchanged official fresh native-source preparation with its original
   180-second qualification budget and cleanup bound. Build/capture every
   module in this candidate with the unchanged `hia/build.py` entry and the
   newly produced selection. Previous native packages are not qualification.
3. Run `hia/tests/test_intuition_encoding_abi.py --library-dir <new-library>
   --build-profile current-locked --rustc <actual-1.96-rustc> --report <new-json>`.
   Retain its two original Cargo dependency commands, seven original Rust
   commands and two bounded native workers. Each retains the existing 60-second
   wall/CPU and 128 MiB file limit; no retries or case exclusions are added.
4. Execute the original complete Intuition default/native `just test` gates,
   then the original Intelligence and Agentd consumer paths selected by the
   existing owner validator. Preserve required fixtures, profile unions,
   compiled custody, original budgets and pre/post admission.
5. Run required scoped `just fix`, the actual original Clippy feature selection,
   and `just fmt --base f7134ce85523c2b7839941c9b14e3e6b90d2640f --check`.
   Any source-changing fix requires refreshed native source admission and the
   affected original gates; it does not inherit the previous source's result.

The existing build-receipt mutation gate must run without an externally
inherited `CODEX_HIA_TOOLCHAIN_JSON`, because that fixture supplies its own
`CARGO_MANIFEST_DIR`. Production consumers retain their explicit source binding.
This is the original fixture's environment contract, not a test-source change.
