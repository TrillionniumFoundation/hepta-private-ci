# Joint91: two fixed full Runtime NDU transactions

This is an implementation qualification after the frozen 64 TRAIN dual-reader
result. It does not select or fit a candidate. The candidate is the exact
384430-byte checkpoint `1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead`,
selected only after the completed 25-target map. The true trained 608e checkpoint,
fixed reference 776d packet, and all 64 original TRAIN public schedules are unchanged.

The earlier fixed partition is used without reselection: ordinals 0 through 31
and 32 through 63, respectively 99,061 and 100,870 augmented states. Each cohort
is below the existing 131,072 cap. A single 64-world request would exceed that
cap and is not used. Every exact serialized typed request is pinned before any
effect and must be at most 3 MiB. No cap or mathematical deadline is increased.

The existing qualified pocket4 full Runtime binary f2785415 and 27-source
implementation 85ad412d are reverified against their full build and source
manifests. A new 0700 task directory contains a disabled-host configuration,
private fixture, store, and guard journal. No service, active checkpoint, model
pointer, credential, or external host execution is changed. The complete trained
JSON is embedded in the F64 overlay. Only the fixed 91 actual Q words differ in
the candidate artifact; the other 4,177 protected words and nonnetwork fields are
checked separately. Exact L1, Linf, and native L2 budgets are checked.

Exactly two `weight_policy_semantic_roundtrip` calls use the cost-only NDU profile.
Each native transaction owns artifact publication, actual artifact readback,
quality validation, durable intent/completion and the whole-byte inverse.
There is no standalone patch or restore RPC. The source artifact itself stays
unchanged. A verified inverse is a new restored artifact, not live pointer rollback.
The actual journal intent and completion files are read back with no-symlink,
single-link metadata checks before and after the read and with full SHA checks;
their recorded semantic identity is checked separately. The Runtime retains its
own stronger descriptor-based journal implementation.

Each half retains its own existing strict positive mean and complete augmented
state noninferiority gates. All per-world quality fields must match the already
retained dual-reader result exactly. The exact dyadic mean is independently
recomputed from 32 roots, then all 64 roots. A quality rejection is recorded and
does not omit the other fixed half; structural/source/transport failures stop
further effects and are preserved. Both halves, both full inverses, all 64 worlds,
29,215 native states and 199,931 augmented states are required for the final flag.
A positive result for one half is never presented as a full-cohort result.

The Runtime retains its 30-second mathematical budget and native compensation
behavior. Each effect must begin within 120 seconds of harness start, with at
least 64 MiB free for restoration; each tools/call has 420 seconds to return,
and the outer supervisor allows 660 seconds. This is a waiting/compensation
window, not extra optimization time. Run on pocket4 at nice 19, one CPU quota,
2 GiB cgroup memory. The only subprocess is the separately owned CLI; EOF and
bounded TERM/KILL cleanup are recorded without claiming descendant quiescence.

All code, exact input hashes, prior reader plan/result, existing owner build,
original source inventory and prior qualification are frozen before dispatch.
Source, input, binary and original artifact identities are checked at the end.
No new draw, fit, held-out measurement, live adoption, market authentication,
population decoder claim, unrestricted global optimum, all-real-cost proof,
or general production NDU guarantee is made.
