# First actual Memory router controls: preserved failure

This archive records one execution of the frozen sixteen-case protocol at
cb004634b79a5bb2739390565e5bf2d19581ef36. The original suite remains **failed**.
The operator job is 1a2bc5982d7-49c7-76cd, with confirmed exit code 1.

M01, M02 and M03 passed. M04 reached an unexpected refusal at its first candidate:
the candidate had two input dimensions and the active artifact had one. The
registered uniform_same_query mode therefore rejected their different raw query
bytes before any public Memory method in that candidate child. The observed
reason was uniform_scope_requires_identical_raw_query, not DimensionsDiffer.
The old result correctly records this scope refusal. Neither the next two M04
feature-map candidates nor M05 through M16 were attempted.

The actual original work was 13 distinct Rust children, 56 explicitly journaled
public method requests, 56 returns, 56 successes, and 9 predictions: 3 initial
and 6 candidate. The method vector is 20 artifact constructions, 19 port
constructions, 8 head-bound calls and 9 raw predictions. This is not a count of
every internal Rust function call. There were no Cell callback entries, integer
pair evaluations, owner state publications, HIA calls, ordinary execute receipts
or previous-trajectory replays. The head edits were manual controlled fixtures;
semantic usefulness and learned model improvement were not measured.

All 51 project sources, the 228 compiled leaf source files, workspace and lock
files, and the actual compiled binary remained bound before and after execution.
The independent source package has 288 members, including the compiled binary.
The archive retains the real builder requests, attachments, every API request and
return, raw stdout/stderr, exact-PID child cost receipts, owner observations,
authority events and the original failure traceback. Historical source amendments,
format/build diagnostics and the earlier zero-model control evidence are retained
as separate original records.

A separate posthoc readback, with zero new Memory or Cell calls, verified all
13 complete original API prefixes and all 13 exact-PID completion receipts. The
original outer report conservatively derives its two nested-completion flags
from overall suite success; those false/unknown flags remain byte-for-byte
unchanged. The readback adds its narrower independent confirmation and does not
rewrite the failed suite as success or recreate private origin authority.

The outer qualification wall interval was 2.673406875 seconds; the enclosing
outer runner interval was 2.693637459 seconds. The qualification and nested Rust
rusage scopes overlap and must not be added. Per-child and per-case costs remain
in the original records. These small controlled execution timings are not
training-speed measurements.

The archive manifest binds every included member to its exact original path,
length and SHA-256. Coordinator lock files and disposable compiler caches are
excluded explicitly. The complete compiled sources and executable are preserved
in the already frozen SOURCES.zip, with compiler/version logs outside that inner
package. The first audit script draft was corrected before any execution after
checking the actual stdout contract; both drafts are retained and only V2 ran.

Any later continuation needs a new protocol and a separate result. A fresh
private-origin readout in another qualification process is real additional work,
not recovery of an old public JSON receipt. M01 through M03 must not be rerun.
