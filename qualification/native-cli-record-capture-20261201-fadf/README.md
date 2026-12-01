# Native CLI record capture qualification

Status at preparation: **NOT_RUN**. This stage freezes the actual product at
`a468dec1a7b91e39c82b82f989c292853ce87294`, the corrected physical fixture stage.
The formatting base is `9a80492efa038559d6817d8f428cb0039046f550`.
Checkout depth six includes this exact base through the preserved qualifier and
source-stage parents.
The runner derives from the previous Native Replay qualifier at
`a44195e1607861c9b406a06915d5387dca975fdc`; its previous Ubuntu result does not
qualify this new product, and the prior macOS runner-capacity cancellation remains
an infrastructure failure with no native execution.

The first CLI qualifier `667c4f0f7e91c7357901d6abe7963979b98809c0`, run
`46631150649`, actually ran 1,207 Ubuntu cases: 1,203 passed, four failed, and
13 original cases were skipped. Its original ZIP is artifact `15480146984`,
409,290 bytes, SHA256
`f5594b12c701f9eb9688650e28d49f45485481222722744851afc0e80522d6be`.
Two new unit fixtures lacked an explicitly private parent; the new physical
fixture configured a signer name different from its reused signing authority.
The existing-target preflight assertion also failed without recording stderr.
This product only repairs those fixture preconditions and adds stderr diagnosis;
all production source bytes, required assertions, and budgets remain unchanged.
The original failure is retained, and no success transfers to this new source.

The original seven complete packages run once on each selected platform, with two
test threads, zero native retries, no test-name filters, and unchanged original
timeouts. The five original required cases remain mandatory. Three new record
unit cases and two actual CLI subprocess cases must each appear once and pass.
The expected complete denominators are 1,207 passed on Linux and 1,205 on macOS,
with 13 original skips on either platform; actual JUnit and the original nextest
summary must agree. A mismatch fails qualification and is retained for review.

The only product-tree change in this stage enables the local profile's original
JUnit report. After preflight, the runner builds the source Codex, signing-task
issuer, and worker CLI, then prepares the same seven-package nextest target set
without running any test harness. Actual Cargo package IDs and nextest
`non-test-binaries` metadata bind both issuer and worker CLI paths. All three
executable hashes and sizes freeze after that build and must remain unchanged
after the complete native tests, scoped `just fix`, and final `just fmt`.
Only the frozen small issuer executable bytes are archived; Codex and worker
executable bytes are not. No tests run after fix or formatting.

The actual subprocess fixture exercises default-off behavior, fresh successful
export, journal replay refusal, expanded serialization refusal, provider failure,
and preflight context/existing-target refusal. Its four controlled provider calls
remain an attempt denominator, including runs that cannot publish a record.
The source unit cases cover private permissions, concurrent no-clobber publishing,
symlinks, parent replacement, and full serialized bounds. The trusted owner-private
directory contract is not complete dirfd isolation against malicious same-UID
directory rebinding. Publication followed by directory-sync failure can leave a
file while returning failure; the runner does not retry inference or remove it.

The source product's export is a bounded local record. It does not grant Memory,
Replay, training, adoption, or payment authority, and cannot cold-rehydrate the
private live observation type. Controlled provider responses do not establish
external teacher correctness, natural user consent, or a complete external agent
trace. All original fixture authority restrictions remain in force.

Exact owned temporary-root helper bytes from
`ab037520e7eec04f6fbb6e457dcd866f832194a4`, its eight original controls, and
cleanup evidence are preserved. This qualifies only the explicit canonical short
temporary-root fixture, not default long-path production behavior. Every failure
retains logs, available JUnit, source identities/diffs, command status, and cleanup.
Selected source pins and hashes are not a full transitive build-input archive.
Measured wrapper wall and waited child CPU exclude checkout/tool setup and are
neither billable learning cost nor performance evidence.
