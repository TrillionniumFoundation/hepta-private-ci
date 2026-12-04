# Actual follow-up CI observations

Head `74f36e5b7cfbce13dd73e98f25dd37bef06d7a94` is distinct from the original
095 head. `API_OBSERVATIONS.json` preserves the job results rather than inferring
success from local tests or an empty status list.

The owned-process workflow's Linux x86/ARM head and prospective-merge jobs
passed. Both macOS jobs are cancelled with no step records; requests for their
logs returned 404 BlobNotFound. The cancellation cause is unknown. They are not
native macOS passes and do not demonstrate recurrence of the original Darwin
cleanup defect.

The prospective-merge next-architecture job ran the complete default-feature
P2P package: 942 passed, one failed, zero ignored. The sole failure was
`rendezvous_fixture_waits_for_initialization_before_starting_request_budget`.
Its client was waiting for the reply header, had received zero bytes and
returned WouldBlock at 204.369870 ms under the original 200 ms allowance. The
raw result alone does not identify whether server scheduling, signature work,
I/O or another cause consumed the allowance. The source and deadline have not
been changed to reinterpret this failure.

The original 358,052-byte artifact's SHA matches its upload log. All 172 path-map
members were checked for size and SHA; the archive and the complete P2P log are
retained here. `ARTIFACT_VERIFICATION.json` records that no native test was rerun.

The exact-source CodeQL API exporter again reached its existing deadline without
complete, stable matching analyses/checks. Its complete decoded log is retained.
The separate local SARIF workflow succeeded; that is not a substitute API verdict.

The PQ workflow's distinct nested source-pin refusal and its subsequent repair
are retained in Chain commit `ce8fa71391c91eaaddaaaff2c5944003d4864e43`.
This directory does not claim that all CI blockers are closed.
