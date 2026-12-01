# Public native pointwise-certificate owner DRAFT

This adds a source-reviewed execution envelope to the mathematical DRAFT
d9a8dcd6394ffe0ea2e5697a24162d164295ec6d. It has not compiled or executed
the new crate. The seven Rust source files and the three public controls are
unchanged. There is no active workflow file or execution branch in this draft.

## Exact work and claim boundary

One release test executable is built from the root roundoff package. Its three
fully qualified test names are each invoked once in a separate process with
--exact, --nocapture and --test-threads=1. No test discovery execution is needed.
The previous exact homogeneous package is only a library path dependency; its
compiler is not called and its controls/reference-policy enumeration are not run.
Only its Cargo.toml, src/lib.rs and src/rational.rs are staged.

The planned success census is the original one: 22 returned binary operations
plus four ReLU word selections, ten complete point evaluations, four failed
point prefixes, ten complete same-DAG certificates, six failed DAG prefixes and
28 exact public reference-action attempts, including failed Qstar-binding work.
Two returned binary words are intentional nonfinite subtraction results and
must be retained before refusal. The three controls' main Work ledgers are
preserved verbatim in stdout and parsed separately. The third control also has
two independent Work(limit=0) node attempts; those are recorded in full stdout
and reported separately, not silently folded into its main Work ledger.

The numerical result is conditional and pointwise. Every accepted returned
binary word is checked against an exact residual bound u*abs(t)+eta. This is not
an independent integer-RNE word oracle for every operation, a whole-domain IEEE
certificate, an old H49 numerical qualification, an ordered-F64 DP certificate,
an authenticated external graph/model, or a Hepta quality improvement. Tiny
exact Qstar reference work is a real cost; it is not free provenance.

## Reused owner and bounded changes

The lifecycle design is adapted from the already completed public native owner
at 42ff003acdb4a5216e316070e42aa4267b894125, run_official.py 12777 bytes /
4d00a41401a8147ed5b4e5d0b3138b01270f5df931d9a383593cbf0789ba8a06.
Its completed evidence is 5602976e84c240de0bf477e712635439088d31e4
(run46636919878, job142605744892). That history is not rerun and does not
qualify this new source automatically.

Changed parts are the fixed three test names and observed-work parser, adjacent
path-dependency source staging, stripped child environment, new resource scope,
and a complete member manifest. The existing create-only output, synchronous
phase receipts, cumulative CPU/wall accounting, conservative UNKNOWN writer
handling and final post-archive budget gate are retained. No P_ALL or whole-tree
cleanup certificate is claimed.

CPU is process CPU plus waited-child CPU observed cumulatively, not a cgroup
instantaneous aggregate quota. Per-command CPU/AS/file-size limits are inherited;
a build's descendants can consume more than a single command's nominal CPU
allowance before observation. The after-command and after-archive acceptance
gates enforce the stated observed budget. An exception/timeout or nonzero build
leaves cleanup UNKNOWN and stops traversal of that command's output tree. No
automatic restart, source repair, larger cap or replacement experiment follows.

## Setup, compile and test resources

The fixed compiler is rustc/cargo 1.95.0 on official Linux x86_64. Setup is one
rustup minimal-profile command. It alone has a 1 GiB per-file limit; every other
command retains 128 MiB. This does not presume the toolchain is preinstalled or
claim a proven maximum installer component size. Setup failure is retained.

The cumulative controlled acceptance limit is 200 CPU seconds and 420 wall
seconds. Each command gets at most the remaining cumulative budget:
setup 60 CPU/180 wall; each of three version/path observations 5 CPU/10 wall;
build 90 CPU/180 wall; each of three controls 10 CPU/20 wall.
The sum of nominal phase walls is not a separate larger entitlement.
Address space is 2 GiB per command. The evidence cap is 16 MiB, including the
member manifest; the test ELF itself must be at most 8 MiB.

The fixed command is cargo +1.95.0 test --locked --release --lib --no-run
--message-format=json in the staged root package. No formatter runs in this
qualification; the final admitted source must already be frozen. Cargo JSON
must identify exactly the root package's one test executable, never a dependency
test. It is whole-hashed, copied once, and that copied ELF runs the three tests.

A fresh CARGO_HOME and target directory are used. No ancestor Cargo config is
accepted. Child environment is an explicit minimal allowlist: PATH, HOME,
LANG, LC_ALL, CARGO_HOME, CARGO_TARGET_DIR, CARGO_NET_OFFLINE, CARGO_BUILD_JOBS,
and optional RUSTUP_HOME. No inherited RUSTFLAGS, compiler wrapper, GitHub token
or provider credential is passed. rustc version, host and actual executable
whole pin are captured; this is not a whole compiler-library closure proof.

## Evidence and failure handling

All source pins pass before the first command. Source is copied with original
repository-relative paths so the dependency is adjacent, then both original and
copied bytes are rechecked after the controls. Phase intent, unmodified stdout,
unmodified stderr, returned exit and cumulative cost are retained.

A returned assertion failure in the known no-child native control is packaged
with its original printed prefixes. An unknown build/command writer is not
traversed; only the controller's own ENVELOPE_FAILURE is published, and the
original directory is not deleted. Ordinary controlled failure stops subsequent
controls; there is no attempt to fill missing evidence by rerunning.

RESULT.json records the returned control/command prefix. MANIFEST.json binds
every archive member except itself. RESULTS.zip is then compressed, fully read
and hashed. FINAL_ACCEPTANCE is separate and requires controls complete, observed
CPU/wall within budget, and ZIP within cap. A late failure does not rewrite the
earlier RESULT or ZIP. Final-receipt writes, stdout, upload and job-exit tails
remain UNKNOWN. Official terminal success and independent full ZIP/CRC/member
readback remain necessary before claiming the run accepted.

The protocol is DRAFT_NOT_EXECUTABLE. The stored workflow.DRAFT.yml is inert and
contains a protocol-hash placeholder. Only later reviewed metadata freezing may
create the unique execution branch/workflow, with exact repository,
github.run_number==1 and github.run_attempt==1 guards. No workflow, compile,
test, model, private array, provider or entropy action is performed now.

## Public output scope

The archive contains only the new public fixture source, exact dependencies,
compiler/build observations, new test ELF and public fixture outputs. No user
account, private input, original model or original scientific result is needed.
Synthetic expected failures are not interpreted as real-service interruption
or recovery. The previously stopped private fault branch is outside this work.
