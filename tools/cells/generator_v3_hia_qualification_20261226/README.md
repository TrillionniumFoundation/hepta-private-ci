# Generator V3: actual Rust versus host orchestration with HIA arithmetic

## Observed result and scope

The fixed set of **102 semantic profiles passed whole-result differential qualification**.
The actual Rust reference compiled and ran on the configured `pocket4` host using
Rust 1.96.0. The comparison path made **4,217 actual HIA `plasticity_delta` calls
that returned**, plus **3 isolated, expected SIGABRT executions** for sequential
Q32 overflow. All returned values also matched an exact Python integer diagnostic.

The result qualifies this finite profile set. It does not prove all-input equivalence
of the generator, establish a production HIA backend, measure learning or speed,
or grant selection, owner, adoption, training, release, or RSI authority.

| Component | Actual execution in this qualification |
|---|---|
| Rust generation, policy checks, trust region, canonicalization and digests | Original `codex-hepta-plasticity` and `codex-hepta-types` source, compiled with Rust 1.96.0 |
| Rust coverage and verification | Original public APIs, including actual malformed-object verification calls |
| Comparison profile/policy validation, sorting, deduplication, checked-u128 trust region, IDs, hashes and coverage | Independent Python host code in `canonical.py` and `host_generator.py` |
| Per-signal delta on the comparison path | Actual HIA-generated ELF, `ctypes` signed-i64 ABI, in a bounded child |
| Scalar diagnostic | Exact Python integer calculation checking a returned value or an expected overflow; it never supplies a replacement native result |
| Host tamper expectations | Explicit expected whole-object mismatch outcomes; the production verifier is actually invoked only by the Rust reference |

Calling the whole comparison pipeline an HIA-native generator would be incorrect.
No production crate was modified to inject a callback or bypass a guard.

## Exact identities

- Production source commit: `26eb2d635916be55600fdd1c47cc4d07d24e2805`.
- All **63** source/manifest files for the two production crates were exported from
  exact Git blobs and checked before and after the build and reference run.
  See `evidence/SOURCE_MANIFEST.json`.
- Frozen decompressed `PROFILES.json` SHA256:
  `eb8a6b1be39fff99b3f9c3c6950a05b11265efc1c6e5b6a290d441277c1840f5`.
- Compressed `PROFILES.json.gz` SHA256:
  `789f40b9667f66aed315f29053da22bf7738f70b149e82a085de24e4f3a8ee87`.
- Actual formatted Rust executable SHA256:
  `4577b4cf788abf1d1c901b018f3b536df144b311ea9585bcc30895fe5e19e0b2`.
- Actual Rust result SHA256:
  `ed51513b3b890720314e148d313d929ccda58dfca2577edb8fd1e97d820f6abe`.
- Actual HIA ELF SHA256:
  `89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`.
- The observed minimal Cargo lock SHA256 is
  `8557ad681f06080b58f46c32768174e1f6212a3c247c4fb4dd8cf5c41a593c01`.

The original workspace is not built in full. The isolated workspace contains the
two unchanged production crates and a research transport, with the observed lock
file retained. `sha2` is 0.10.9; `serde_json` 1.0.157 is used only for transport.
This is a Rust-library reference result, not a test of the complete product runtime.
Executable reproducibility across different build paths/toolchains is not claimed.

Primary implementation references at the fixed commit:

- [V3 generator, validation, trust region, identity and digest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/src/generator_v3.rs)
- [Mutation policy verification and authorization](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/src/parameter_mutation_policy_v1.rs)
- [Production fixed-point operations](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-types/src/fixed.rs)
- [Digest framing primitive](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-types/src/digest.rs)

## What the profiles cover

| Area | Exercised behavior |
|---|---|
| Profile header | Nonzero context, norm count 0/256/257, scale count 31/32, signal count 4096/4097, signal-scale product 4096/4112 |
| Mutation policy | Grammar/context nonzero, canonical rule ordering, duplicate rules, digest mismatch, 4096/4097 rules, missing rule, context/layer mismatch, escaped bounds, every protected surface |
| Signal and scale validation | Missing/duplicate layers and parameters, zero norm/evidence, inverted bounds, zero/negative/too-large/duplicate scales, selected error-order cases |
| Native arithmetic | Signed updates, negative subquantum truncation, sequential-rounding counterexamples, zero clamped away from zero, MIN/MAX surviving before clamp, overflow before a later zero |
| Candidate construction | No-change context identity, full 32-candidate set, scale saturation deduplication, exact omitted-zero deltas, canonical sorting |
| Trust region | Inclusive layer/global boundary, one raw norm unit below, checked baseline sum, squared sum, multiplication overflow, early layer rejection before a later overflow |
| Content binding | Changed artifact/window, evidence, bounds, norms, grammar, or multipliers; exact candidate IDs and generator digest |
| Coverage | Every terminal, all four gap reasons, zero/duplicate/unexpected/missing gap and expected-set errors, sorting, receipt digest and signing payload |
| Verification | Whole candidate identity, omission, ordering, generator digest, coverage digest and terminal tampering |

There were **50 successful generation results** and **52 generation rejections**.
Of the 50 generated sets, coverage construction returned **41 receipts** and
**9 expected errors**. The successful terminals were:

| Terminal | Profiles |
|---|---:|
| `UpdateCandidates` | 28 |
| `NoAdmissibleUpdate` | 7 |
| `ZeroEligibleSignals` | 5 |
| `PolicyDisabledUpdates` | 1 |

The Rust public verifier actually performed **269 tamper checks**: 50 each for
generator digest, candidate identity and candidate omission; 37 candidate-order
checks; 41 each for coverage digest and terminal. It also verified each unmodified
successful result. The host compares full JSON objects, including ordered candidates,
exact decimal integer strings, all evidence/bounds fields, complete receipts and
signing bytes. It does not reduce comparison to hash equality alone.

The two profile-order and coverage-order metamorphic groups matched after removing
only the case name. Counts are qualification coverage, not evidence of agent capability.

## Numerical and validation details that matter

Native arithmetic preserves the production sequence
`trunc(e*m/2^32)`, then `trunc(previous*eta/2^32)`, then
`trunc(previous*scale/2^32)`, followed by clamp. Each intermediate must fit i64.
An earlier overflow is not rescued by a later zero, small scale, or clamp.

After validated `0 < scale <= 2^32`, the last multiplication cannot enlarge the
magnitude of a valid i64 intermediate; third-stage overflow is therefore unreachable
in a valid V3 profile. The earlier scalar kernel qualification has a broader input
domain than these generator profiles.

The host reproduces checked **u128** operations and their evaluation order, not
unbounded-integer inequalities that silently accept an overflowing Rust expression.
A trust calculation overflow is an `Arithmetic` error. An earlier sorted layer
rejection can stop evaluation before a later would-be overflow. Both were observed.

The comparison policy is verified once against a private copy, then indexed for
signals. Rust re-verifies the same immutable policy on each authorization call.
This avoids repeated host work without changing the finite profile outcomes;
no performance comparison between these paths is made.

### Observed contract boundary requiring a design decision

`empty_signals_policy_context_not_authorized` uses a valid policy whose artifact
differs from the generator profile, with zero signals. Actual Rust generation and
coverage succeed with `ZeroEligibleSignals`. The current source checks profile-policy
context equality inside per-signal authorization, so the empty loop performs no
such check. An internally valid policy is not proof of its binding to this profile.

This fixture records current behavior; it does not bless it as a desired contract.
No update or mutation authority is produced, and no production guard was changed.
If the intended contract is that every no-change receipt also carries a policy for
the same artifact/window, that requires a separate explicit production fix and
regression test. This finite differential success does not close that design issue.

## Isolation, failures, and review

The Linux x86_64 ELF is read once, checked against the expected digest and ELF header,
copied to a memfd, sealed against write/grow/shrink/further seal changes, and queried
to confirm mask 15. There is no unsealed fallback.

Each profile runs in a separate bounded process with core dumps disabled. Every
call writes an invocation record before entering native code and a return record
afterwards. A native abort is accepted only for SIGABRT with one pending invocation
whose exact integer diagnostic predicts sequential overflow. Segmentation faults,
other exits, malformed traces, timeouts, scalar mismatches and full-result differences
fail qualification. SIGABRT does not identify the internal trap cause.

The reference SHA/input SHA/executable SHA checks bind supplied evidence; the local
qualifier does not itself execute Rust. Actual execution is established separately
by the preserved host job, build/run receipts and full reference output.

`evidence/ATTEMPTS.json` retains unsuccessful work as well as success:

- The x230 probe had an unresolved remote job-directory failure and was not retried
  under a new execution key or used as successful compute evidence.
- The first offline Cargo build failed because the serde_core 1.0.229 archive was
  missing. A locked build downloaded that package with Cargo's existing checksums,
  then completed. No dependency checksum was fabricated or disabled.
- An initial profile upload failed because the local tool result was truncated.
  The attempted reference job consequently exited before executing Rust. Both failures
  are retained. A complete bounded-chunk upload was SHA-checked before the next job.
- `just fmt` scoped to the research runner succeeded; the subsequent locked offline
  build and actual 102-profile reference invocation succeeded. Production source
  checks remained unchanged.
- Independent review found no false-PASS main path. It identified an all-infrastructure-
  failure CLI-summary issue from initially absent counters. The counters were initialized
  to zero, and actual qualification was rerun. `QUALIFICATION.json` is the earlier
  successful receipt; **`QUALIFICATION_REVIEWED.json` is the final reviewed-source receipt**.

The full actual native invocation traces are retained in `NATIVE_TRACES.tar.gz`;
`QUALIFICATION_REVIEWED.json` binds the individual trace and host-source hashes.
`RESULT_SUMMARY.json` is an aggregation of actual results, not an additional experiment.

## Reproduction

Use an authorized checkout containing the pinned Git objects. The image from the
adjacent Q32 package must have the exact SHA above. No HIA compiler/model call is
required to rerun this existing artifact qualification.

```sh
G3_PACKAGE=/path/to/hepta-private-ci/tools/cells/generator_v3_hia_qualification_20261226
HEPTA_REPO=/path/to/hepta-private-ci
G3_WORKDIR=/tmp/hepta-generator-v3-reproduction/workspace
cd "$G3_PACKAGE"
gzip -dc PROFILES.json.gz > PROFILES.json
python prepare_workspace.py --repo "$HEPTA_REPO" --revision 26eb2d635916be55600fdd1c47cc4d07d24e2805 --destination "$G3_WORKDIR"
cp evidence/Cargo.lock "$G3_WORKDIR/Cargo.lock"
cd "$G3_WORKDIR"
just fmt
cargo +1.96.0 build --locked --offline --release -p hepta-generator-v3-reference
target/release/hepta-generator-v3-reference "$G3_PACKAGE/PROFILES.json" /tmp/hepta-generator-v3-reproduction/RUST_REFERENCE.json
```

If an archive is absent, a normal locked Cargo build can fetch the missing dependency
with checksum verification; record that attempt. Use the newly observed reference
and executable SHA values when testing a newly built reference. To check the already
recorded reference directly against the exact existing HIA artifact:

```sh
cd "$G3_PACKAGE"
python qualify.py \
  --image ../hia_plasticity_q32_20261226/native/program.elf \
  --image-sha256 89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099 \
  --profiles PROFILES.json --reference evidence/RUST_REFERENCE.json \
  --reference-sha256 ed51513b3b890720314e148d313d929ccda58dfca2577edb8fd1e97d820f6abe \
  --rust-executable-sha256 4577b4cf788abf1d1c901b018f3b536df144b311ea9585bcc30895fe5e19e0b2 \
  --out /tmp/hepta-generator-v3-reproduction/QUALIFICATION.json
```

All outputs must be new paths. The run budget is 120 seconds overall, at most
12 seconds wall time and 8 seconds CPU per native profile child. Rust transport
requires decimal strings for i64/u128 data, avoiding JSON-to-JavaScript precision loss.

For review, this package can be split into (1) exact-source Rust transport and fixed
profiles, then (2) host/native differential execution and evidence. Production Cargo,
Bazel, default backend, owner and adoption logic are outside this change.
