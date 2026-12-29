# Actual Memory feedback kernel qualification V1

The first registered F01–F08 execution passed. It used the original compiled
Rust HMCELL3 builder for eight real four-head readouts, with 24 outer API
requests and 24 returns. This is a finite gain, quantization and readout
qualification. No live feedback Cell owner, training update, reward, or
semantic utility was executed in this batch.

Source commit: 90d738c7cf4bbf9f4f8fb8d4f0aa1100e1597ebd.
Protocol: PROTOCOL_V1.json, SHA256
5968058fa686703ca9718731b7e494ef5ccd1b2aa3d2ded954f2b196b58e0057.
The bound manifest contains 102 project files: 88 original query files and
14 new feedback files. Its SHA256 is
ec49b3d9c4b559344e6487a85ce3bb7753ef858d551958877d4b8bf7fb8217bd.

## Findings

| Control | Actual Rust predictions | Recorded outcome |
|---|---:|---|
| F01 | 2 | The adjacent state words crossed a real Q12 encoding boundary. The observed grid ratio was 4096, while the continuous proxy gain is 2. |
| F02 | 0 | The integer G/J guards imply alpha=15/16 and epsilon=773/(4Q). The strict feedback threshold reaches alpha=1 at lambda L=10/3. |
| F03 | 2 | The high-gain artifact was refused by the feedback gate before any Cell dispatch. Its actual raw readouts were retained. The ideal directional derivative using the actual local coefficient is 298271925/134217728, greater than 2. |
| F04 | 0 | Reducing the same high-gain artifact's external coupling to 1/24 satisfies the registered common bounds. Existing Rust projection receipts were not rewritten. |
| F05 | 4 | A two-hidden-unit artifact retained a real nonlinear four-head readout under the gain limits. This is a capacity example, not a semantic score. |
| F06 | 0 | All three complete endpoints passed G/J. An active-relative three-word edit passed; the six-word aggregate failed and retained the previous pending object. Equal center outputs were not used as a function-equality claim. |
| F07 | 0 | Two explicitly labelled scalar arithmetic evaluations gave a two-cycle despite a contractive continuous map. This was not a Memory or HCSN execution. |
| F08 | 0 | Four pure guards refused an invalid encoder range, negative coupling, fewer than four real heads, and a gain witness from a different first layer. |

Here S=4096 and Q=2^24. The common perturbation radius is 773/4194304.
F01 and F07 explain why the ideal contraction proof needs an explicit
quantization perturbation term: it does not establish uniqueness of a
quantized fixed point. F03 is a local noncontraction example; no divergent
HCSN trajectory was run. F04 and F06 are mathematical admission checks, not
extra Rust predictions or executed weight training.

## Exact execution and accounting

The unique durable job was 1a2bd4d6563-49c7-a197, terminal succeeded, exit 0.
Its qualification PID was 55452, also exit 0. The eight owned Rust PIDs were
55462, 55468, 55472, 55474, 55476, 55478, 55479 and 55481. Execution identity,
rather than an assumption that PIDs cannot be reused, binds each original.

There were eight explicit artifact-constructor calls, eight port-constructor
calls and eight raw predict_q12 calls. All 24 requests have successful original
returns. Internal port construction decodes the artifact again, so the
unchanged source implies 16 artifact decodes on success; these are not 16
predictions or an independently instrumented counter.

There were zero host Cell pairs, HIA calls, ordinary execute receipts, Rust
head_edit_bound calls, Circuit state publications, artifact adoptions, training
updates, risk reservations and old-query replays. Eight private readout origins
were issued. They do not grant a production model adoption or source lease.

The full outer wall time was 1,369,778,875 ns and parent CPU 53,729,000 ns.
The qualification measured 1,251,605,208 ns wall and 147,292,000 ns CPU.
The exact qualification PID wait4 observation reported 0.15381599999999998
user seconds and 0.094307 system seconds. These scopes are preserved literally
and are not added to nested Rust usage. COSTS.json retains every child and
factory scope, plus every actual API call duration in PREFIX_READBACK.json.
This small fixture run is not a BP or training-speed benchmark.

## Original readback and archive

RESULT.json is 190,053 bytes, SHA256
c29f1464c4e0536209d831c606b87617a21e9d46f9ce8483f1be3772997cd5f3.
The independent postrun reader checked the original files without calling the
model, rerunning a mathematical control, or replaying a Cell.

It matched all eight request/return chains, all 88 Rust journal records,
143 caller records, 56 original authority records, exact-PID completion and
rusage, literal registered outputs, raw input bytes, artifact/header/head
dimensions, original Rust origin bodies and private-origin identities. It
also checked the source before/after equality, all 102 current Git bytes,
228 compiled source-map files plus the two workspace templates, and the
original binary.

EVIDENCE.zip is 11,033,001 bytes, SHA256
e56a4860396eeecd734c4a9182ba8fa6e0c9e507fdf28cf2a26db690ec3ef425.
Its 227 unique members contain 226 payload files, including all 173 original
run files. Every archived payload was compared byte for byte with its original.
ARCHIVE_MANIFEST.json records paths, sizes and hashes. INDEX.json gives a
small entry point; summaries are each below 32 KiB.

Inside the archive:

- actual-run/ contains unchanged RESULT, FINISH, stdout/stderr, all child
  requests, API streams, attachments and private readout raw bodies.
- postrun-readback/ contains the executed reader, PREFIX_READBACK.json,
  COSTS.json, RESULT_SUMMARY.json and SOURCE_READBACK.json.
- frozen-plan-v2/ contains the exact command, source manifest, Git bindings,
  original source package and static preparation record.
- original-preparation-failure/, original-source-freeze-failure/ and
  binary-recovery/ retain preparation failures and recovery records.
- independent-static-review/ retains the separate proof and gain-code reviews.
- execution/ retains the original launch request, terminal status and outputs.

## Preparation failures and scope

The first static source freeze encountered two tool-created coordination lock
files; its failure was kept and only those identified empty, unlocked files
were removed. Later static packaging found the previously compiled binary
absent at its original path. That failed preparation was preserved.

The exact 2,271,312 original bytes were recovered create-only from the earlier
query SOURCES.zip member compiled-build/hepta-memory-router-builder. The
restored SHA256 is
3f82fbef263f2fb681187da65fadb229546226976b11e1c75a32831b3ce4e961.
The disappearance cause is unknown. Recovery did not compile or execute a
model. The successor package retained the same 102-file source manifest.

The earlier failed model-control suite remains failed; the earlier successful
query qualification remains historical evidence. Passing these eight controls
does not implement the next state-feedback owner. That separate implementation
must actually read Memory from retained state, preserve independent value,
feature and Memory ages, hold source authority through completed use and one
publication, and preserve already published clocks after a later return failure.
