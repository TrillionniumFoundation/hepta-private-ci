# Restore an actual publication ACK without a retained Published handle

## Exact boundary repaired

Stage 1 and Stage 2 reopened original journal/witness and Artifact owner files,
but retained the in-memory PublishedCellHeadArtifactV1 value. Those experiments
did not demonstrate restoration after that capability was lost. Stage 3 added
real independent CLI process restoration of the original Memory source, but
explicitly did not restore Artifact CURRENT publication.

This stage adds CompletedCellHeadPublicationV1::read_current_publication.
The host reopens the actual owner with its independently retained required head
floor and enters the original current Memory source. A retained original request
is only a historical lookup descriptor. The actual Artifact owner validates its
checkpoint, durable ACK, signature and payload before a new private Published
handle can be returned. No public receipt decoder, publish replay, new signature,
grant issuance or model selection is used.

The API separately binds the candidate selected by the strict original journal
and full manifest/payload, and the caller-selected exact current registry head.
Both fresh CURRENT reads must match that head pin. All current source, owner,
manifest, full ancestor and withdrawal checks still run.

Registering another artifact does not automatically elect a model or revoke
the older candidate. An older still-eligible candidate may be explicitly selected
under a freshly chosen correct registry head. An old CURRENT pin cannot claim
to describe the updated registry.

## Real regression

The main test fits and publishes one synthetic candidate, then publishes a
separate eligible baseline artifact to advance the actual registry. It drops
the original Published value, journal and Artifact owner before entering a new
scope and reopening the actual files with the retained required CURRENT floor.

It proves exact ACK equality, zero new publish calls and zero terminal publish
replays during recovery, then loads the recovered payload and enters the original
with_current_parent boundary. Negative cases cover missing ACK, wrong operation,
manifest/payload/signature drift, stale CURRENT pin, missing required floor head,
actual ancestor withdrawal and actual original-source revocation.

The ancestor result is explicitly matched as Manifest(WithdrawnDataset).
Withholding the retained floor head record yields CurrentHeadRollback.
Original-source policy revocation prevents entry into the recovery callback.
The original ACK with a stale CURRENT pin refuses, while the same eligible
candidate with the refreshed exact CURRENT pin succeeds.

A second isolated test grants an original ten-second test-source window, fits
and publishes once, drops the Published handle, and restores successfully before
expiry. It waits only for that actual original window, without changing the host
clock or renewing a policy, then checks that Memory AccessDenied prevents entry.
The production operator's 300-second TTL is unchanged. This is a bounded
permission regression, not a training-duration experiment.

Both tests use a new scope in one process. Full Artifact CLI subprocess restart
remains the next integration step. Issuer configuration and the original signed
request are retained as lookup data; no old Published value survives.

## Initial qualification (retained f07 source)

The following run belongs to the original version before the explicit second
pin comparison described below; it must not qualify the later source.

    just test --locked --offline -p codex-hepta-agentd \
      --test cell_head_publication_reopen --test-threads 1 --retries 0

Nextest ef3ac7e9-96a5-428b-9d3a-7e7d7fd1ea39: **2/2 PASS**, 12.955 seconds
(expiry 9.509 seconds; recovery 3.445 seconds). Two synthetic fits and zero
provider calls. The first build failed on a test-only access expression; it
ran no tests or fits. That failure and the complete log hashes are retained.

Tested codex-rs tree: 35d99931bc3879328fc334e568d89d1496113ddc.
Formatted tree: 75da11ab2629a0c488d2697c06b8fcadac18d2b9.
just fix and just fmt succeeded. Tests were not rerun after style, per repository
instructions. Two unrelated old formatter changes were restored. No dependency
was added and Bazel was not run. This is the calibrated Mac projection
qualification, not a full upstream-tree or production-deployment claim.

The main test ends with its source revoked and ancestor withdrawn; the expiry
test's source is expired. Archived bytes are historical. This stage grants no
evaluation purpose, adoption, independent utility, reward settlement or global
foundation-model election.

## Review correction: explicit second CURRENT pin comparison

Independent review found that the first version compared the exact selected
CURRENT head only after its first read, although this document said both reads
must match. The second read already ran the actual owner's complete CURRENT and
lineage checks, but omitted that explicit caller-pin comparison. This revision
adds the same comparison after the second read. This is a contract and
documentation consistency correction, not evidence of an exploited race.

The owner's OS writer fence is held for its entire lifetime. The API borrows the
owner immutably; publishing requires mutable access. In addition, owner
revalidation compares the observed disk head and record count with the owner's
in-memory registry. The regression now attempts to open a real second owner for
the exact same root during the second clock observation and observes the exact
Host(WriterFenceBusy) error. It does not bypass the owner, mutate CURRENT by
hand or claim that a legitimate concurrent publication succeeded.

Nextest 716bc8c0-59d7-4edd-bbc0-a3daa23413df: **2/2 PASS**, 12.774 seconds
(expiry 9.500; recovery 3.272), two further synthetic fits and zero provider calls.
Stage 4 therefore has four synthetic fits across its two qualified source
versions; these are permission regressions, not independent quality samples.
Tested codex-rs tree: 15ab32babe55356b6df6d873cea26b5d9f947d94.
Formatted tree: b01713e1424bf4aa7c84f2a34dab250202c73e5b.
Scoped just fix and just fmt returned zero, without an after-style test rerun.
The expiry test is now a sibling support module; the main test is 464 lines.
The original compile failure and f07 run remain unchanged. New raw boundaries,
writer-probe observation, identities, log hash and verification are under
pin-recheck/. The same-process and no-adoption limits still apply.
