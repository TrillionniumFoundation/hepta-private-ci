# Original-owner HTP cleanup candidate

Status: SOURCE CANDIDATE. Not Android-compiled, not merged into the actual App JAR,
not signed, not installed, and not a real cleanup or business result.

## Observed source problem

The complete original parent Session was recovered from published Git blob
7236eaab47067780f0d64cd17dce0877753b88a3 by appending one LF. The resulting
232698 bytes exactly match the recorded parent SHA256
b5a53def220bf041dc600169787bb28b9635bed9f1d6bc521c3c6f813445412f.

Its startWorker creates a new Thread(operation, name). Run.run calls endTask once,
publishes its original terminal result, calls session.finish, then returns.
The original UI Stop handler routes an active GeneralApp Run to generalApp.stop;
after the Run finishes, the ordinary idle Stop path reaches
engine.cancelActiveFromUser. That original engine queues retained reconciliation
on its own executor. Its original retained task predicate requires a child process
and is unsuitable for an in-process native bank.

The later frozen-r5 Session patch, 3455 bytes / SHA256
8b85ed840466e2c78090e7c22359d14514604ed4b2885e91f003be4f2470bd19,
is referenced in actual 025 provenance but is not available here. No Session Run
source is reconstructed or replaced from that missing patch.

## Implemented candidate path

The new GeneralAppHtpOwnerLoop wraps the existing Operation on the same original
Thread. It does not create a replacement numerical worker. HTP beginTask requires
this scope before claiming the model slot and attaches a cleanup callback before
native allocation. The Binding still retains the actual partial-open dense holder.

After the original Run body returns, an unknown cleanup leaves that original
Thread waiting on a condition. A failed original close is not automatically
retried. If the body exited before its ordinary cleanup callback was observed,
the original owner makes one initial cleanup attempt. No model/input/display API
exists in this helper.

LocalModelEngine has a distinct in-process retention method. It requires the
original TaskExternalLease, task owner Thread, exact HTP runtime family, ending
state, no child/request, and the concrete ticket created on that owner loop.
The previous child-process predicate and method remain unchanged. A foreign or
replacement owner cannot register.

The existing captured user-Stop reconciliation executor checks the retained
lease/ticket and only signals the owner condition. One submitted deadline, at
most five seconds, includes queue and wait time. It is a cleanup-only window; it
does not change any original task, open, event or candidate inference deadline.
Only the original owner calls endTask/nativeClose. Concurrent requests do not
create concurrent closes. An expired queued request does not start a close.

If native close has already begun and exceeds that window, the waiting caller
returns pending. The original owner and model slot remain retained. There is no
claimed hard-abort bound. A later actual cleanup success is factual cleanup only.
The actual native receipts, durable cleanup terminal and original slot release
still follow the existing HTP adapter path. The old business result remains as
published; model cleanup does not grant background-resource or business success.

The original worker exits only after its cleanup callback reports known cleanup.
Interrupting its idle wait does not invent cleanup or transfer ownership. No
unknown handle or closed-tombstone text releases the original model slot.

## Preserve the actual Session rather than replacing a missing amendment

PatchHtpOwnerLoop.java is a HOST build tool. It takes an explicitly SHA-pinned
actual classes JAR. It inserts exactly one static wrap(Runnable) call into the
existing private GeneralAppSession.startWorker(Operation,String) method, between
the original operation load and Thread constructor. It refuses a changed
constructor/operand shape, duplicates, or an already amended method.

It then checks the original constant-pool prefix/version, original fields, every
other method's raw bytes, class attributes, JAR inventory and every non-target
entry. All actual GeneralAppSession$Run and other nested classes remain byte
identical. Thus the unknown frozen-r5 Run amendment is carried from the actual
input JAR; it is not inferred from the older source.

The tool bundles no helper and is not an APK builder. The source candidates must
be compiled against the actual original App/Android classpath; their output must
be added by the real incremental build. The resulting APK must pass the original
signed-installed binding and background-only controller gates.

Build-tool compiler/runtime flags on a real JDK 17+ are:

    --add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED
    --add-exports java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED

The actual input JAR pin must come from the reviewed 026 build, not a guessed file
or an arbitrary replacement. No such JAR has been processed by this candidate.

## Actual artifact packager

prepare_htp_artifact_bundle.py consumes the actual future ARM64 JNI binary and
its explicitly pinned source evidence, plus the eight unchanged R4 runtime
libraries. It checks the pinned App inventory, AArch64 ELF, exact SONAME, six
GLOBAL/DEFAULT/FUNC JNI exports, and all runtime bytes. readelf inspects a private
snapshot of the bytes that will be emitted. Every DT_NEEDED is recorded; a
direct QNN or HeptaFp32 DT_NEEDED is refused for this provider-table route.

It emits APK inputs and a truthful preparation report only. It neither constructs
a JNI binary nor claims source-to-binary reproduction, Android execution, hardware
precision, successful cleanup or business adoption. Model/HIA assets are unchanged.

## Remaining qualification

- Retrieve the exact 026 TaskCancellationQueue implementation and finish the
  unchanged awaitDrain/lock-order review. Current helper/adapter/engine and amendment
  source reviews found no additional blocking fix; they do not supply that missing source.
- Supply and pin the actual 026 classes JAR, amend it, and verify the output report.
- Compile the complete Android candidate against the actual original classpath and
  SDK; compile the real JNI/QNN bridge with the actual NDK/SDK; inspect the real ELF.
- Verify the actual final UI Stop route and pending cleanup loop on Android.
- Preserve the original 64-candidate 1500 ms window. Standalone R4 timings do not
  establish that App requirement.
- Obtain real same-owner native cleanup, numerical and background virtual-display
  App receipts. These source files grant no phone qualification.

## Actual HOST execution update

The real JDK 21 compiler accepted the helper and amendment tool with -Xlint:all
-Werror. The owner protocol suite passed 21 cases. The complete portable runner
then passed the same 21 cases plus eight source/fixture gates: unique full parent
anchor, unpatched/patched scope behavior, other method/entry preservation, and
wrong-pin/repeated/different-constructor refusals. Tool chunk 8ae703 returned exit
0 and passed true. These used synthetic cleanup predicates and clearly labelled
HOST JAR fixtures; the actual 026 JAR was not processed.

The environment went offline before /tmp/daf91a-razr-owner-full-r1-a1/RESULT.json
could be copied or read in full. Its exact observed console is preserved as an
observation, with no invented raw-result SHA256. The separate 46-case suite has
an actually read 20206-byte RESULT.json, SHA256
6efac56ae987999bb13e8baee49fd30c5c1703e7fc29567a28c9b89f3c0a9019.

The exact 026 TaskCancellationQueue implementation has not yet been retrieved
and bound to the installed build for the final Stop/drain-chain review. Its
existing behavior has not been modified; actual 026 call-chain qualification
remains open until that source/class identity is established.

## Complete owner HOST rerun with preserved raw files

The original /tmp report was absent when the workspace returned. It was not
reconstructed. Root requested one new run with the same fixed runner blob
833d4c1cddaabb21dfa20b22fa5a40c9f8fb61c8, 13089 bytes / SHA256
05cc432111ad92b4b580dbbd16befbc50cabb04ad76415342bb52f397242db1a.
No production source changed and the separate 46-case suite was not rerun.

This new host-owner-full-r2-a1 run returned exit 0 and passed all 21 owner cases
and eight HOST source/fixture gates. Its full original RESULT.json was read back:
18279 bytes / SHA256
2145aef1e44ca6595098ae02d086de9e6e8ba9766221b6625027ce5574135723,
Git blob 02bdecd386947267bb1e380162f46075f2dd5ec9. All 24 command streams,
six input source snapshots, original-source structure proof and fixture amendment
proof are retained. A separate post-run identity index confirms the raw stream
hashes, exact source pins and unchanged original inputs. These are HOST fixtures
and synthetic cleanup predicates; no production native close or actual App slot
was exercised.

The older helper/tool compile report d3d0788be2441b67b40547aecc169ae7dfe8bc98
also explicitly binds the current 7826-byte helper and 13803-byte amendment tool.
The previous manifest labels NOT_COMPILED and NOT_EXECUTED were stale metadata.
The corrected manifest records HOST_COMPILED_NOT_APPLIED_TO_026 for the tool,
actual HOST execution for executable fixtures and runners, and documentation-only
status for README.md. Actual Android compilation and actual 026 JAR amendment
remain NOT_EXECUTED.

A later independent read-only review found TaskCancellationQueue.java in the
historical 568765 source archive: 8063 bytes / SHA256
fe9b0717a548735d0e576dfad675deb9b91b41f0c17b3adfd310ed453a664c7b.
That historical implementation waits outside the Ticket lock, treats a zero wait
as nonblocking, and performs signal/drain work outside the relevant monitor.
Its identity has not been tied to the current 026 Queue class. This source review
narrows the missing dependency; it does not close the actual 026 provenance or
Android execution gate.
