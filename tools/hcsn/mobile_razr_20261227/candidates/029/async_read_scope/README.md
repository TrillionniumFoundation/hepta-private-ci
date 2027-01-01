# HCSN calendar asynchronous read correction

The real 028 Ctrip query entered the flight form and opened the calendar. Its first complete screenshot read then failed with `HCSN_SEARCH_REQUEST_RETIRED_OR_CHANGED`. The task and calendar deadlines were still live. The screenshot cooldown queue invoked a read guard on its worker thread, while the retained `CurrentTask` callback required the original request owner thread.

## Change

The request now has a separate `requireReadScope()` method. The retained task and immutable search provenance use this method during screenshot reads. It retains cancellation, original task identity, runtime and adapter identity, selected installation, display, generation, owner text, authorization, and the original deadline checks. `requireScope()` still requires the original owner thread before calling the same liveness checks. Publishing the search origin and claiming calendar, arrival-city, or flight-query work explicitly require that owner thread.

The exact merge modifies seven existing methods and adds three methods across Request, Proposal and SearchOrigin. The class merge preserves 96 existing methods and eight later routing overlays that are absent from the historical source snapshot. The three original class entries were checked against both actual 027 and actual 028. The 028 MainActivity and all unrelated entries remain outside this donor.

## Reproduction and packaging

`source/baseline` is the pinned historical source snapshot; `source/candidate` is the corresponding correction. These sources provide method donors. `ApplyReadScopeOverlay.java` applies an explicit method allowlist to the pinned actual 027 JAR and verifies affected baseline semantics before changing them. Its output supplies exactly the three corrected entries for the actual 028 JAR. Full replacement from the partial source snapshot is rejected because it would discard later routing methods.

`ScopeBytecodeAudit.java`, `ScopeTestPlatform.java`, and `test-src` contain the regression machinery. The platform facade and the Android clock, process, JSON and installation fixtures are HOST test inputs and must never enter the APK. The regression exercises the real ScreenshotCooldown, CalendarReadGrant, CurrentTask and request/origin call chain around those explicit platform boundaries.

The original variant passed 29 checks with 11 expected refusals and reproduced the first-read rejection without invoking screenshot capture. The corrected variant passed 140 checks with 47 expected refusals and completed two synthetic reads. Foreign-thread proposal submission, origin publication and all three claims remain refused. Cancellation, changed task identities, physical displays 0/1, changed generation and deadline changes remain refused. `REGRESSION.public.json` records the original result and artifact hashes.

This is a functional change reserved for version 568766029. This source publication records a HOST-qualified correction; the signed APK, installation and new background flight query must be recorded separately after their actual results exist. It does not change model weights or establish a general foundation model.
