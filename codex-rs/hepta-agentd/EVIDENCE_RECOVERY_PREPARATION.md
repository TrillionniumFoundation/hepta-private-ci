# Evidence image preparation

Ordinary Agentd entry points require an authenticated V4 recovery frontier and its separately retained signer trust file. The existing V1 public data type and signing-byte function remain available for compatibility; a V1/V2/V3 file is not accepted as a V4 startup authority.

## First initialization

Stop the registered Agent and stop its Supervisor's admission before maintenance. Use the exact canonical Fleet root, Agent id, and stopped Registry generation:

    codex-hepta-agentd --prepare-evidence-recovery-image initialize --fleet-root /canonical/fleet --agent-id AGENT_ID --generation GENERATION

This explicit maintenance branch runs before daemon Root-lane adoption. It checks the registered stopped generation, holds the original writer.lock, and retains the registered home/run directory identities. Initialization refuses an existing image. The ordinary Evidence owner creates the private database and installs its original migrations. Existing directory and file permissions are not repaired or relaxed.

The command prints unsigned JSON after the exact database pool is closed and the Registry record is checked again. It does not generate a signing key, create signer trust, bind a store id, or admit a running Agent. A separately held recovery authority must approve the reported V3 snapshot and issue the V4 frontier. Supply both actual frontier and trust paths through the existing --evidence-recovery-frontier-file and --evidence-recovery-frontier-trust-file options; keep those files outside the Agent home, run, workspace and Fleet rollback bundle.

The test Fleet uses this same product command at registration, then signs the returned snapshot with its explicit test-only authority. It does not refresh that frontier on restart.

## Existing image migration

    codex-hepta-agentd --prepare-evidence-recovery-image migrate --fleet-root /canonical/fleet --agent-id AGENT_ID --generation GENERATION

Migration requires a physical existing image with a retained applied migration ledger. An absent, empty or unidentified database is rejected. The existing Evidence migration owner validates applied versions/checksums before installing only missing original migrations. The command never rewrites a SQLx migration ledger or enables ignore_missing.

The output preserves any bound store id and reports the resulting snapshot. Approval and reissuance by the external recovery authority are separate operations. Migration does not turn a stale signed frontier into authority for the changed image, nor does it permit a new provider dispatch.

## Lifecycle and platform boundaries

The actual writer lock excludes cooperating daemon writers. Registry and directory/file identities are checked around preparation and after close. A changed lifecycle record fails preparation; the caller must keep Supervisor admission stopped for the operation. These checks do not claim protection against a hostile same-user process that bypasses the existing owner protocol.

Unix uses the existing private-owner/inode checks. Windows uses the existing private-state DACL, no-reparse, single-link and file-identity implementation. New Windows behavior still requires native Windows qualification.

The read-only startup preflight does not migrate or bind an image. Existing single-threaded credential/descriptor setup, Config loading, writer-file preparation and legacy Fleet metadata compatibility can precede that preflight. It must not be described as a whole-process no-write boundary.

For normal Result returns, the runtime closes the same admitted Evidence pool after the existing task cleanup. The existing forced-abort fallback joins top-level RuntimeTasks; a nested Control JoinSet drop requests cancellation but is not proof that every accepted continuation was awaited. Pool close is not a substitute for that stronger task-join claim.

## Direct library and controlled example callers

The Fleet process fixtures invoke the real preparation command before their first start. The Cell library test and selected SmolLM fixtures call the same production preparation owner on a separate fixture thread before the original Stopped-to-Starting transition. They sign only the returned actual snapshot with their controlled fixture authority. The Native capture process fixture uses the actual Agentd command. These fixture keys do not constitute product enrollment.

SmolLM restart reuses the two originally staged paths. It does not initialize again, migrate, refresh a signature, or replace an advanced image with a new checkpoint. The runtime still validates the supplied files and exact current snapshot. The real-model cases remain ignored by default; compiling their setup does not qualify model execution.

The opt-in Native Memory example has a separate preparation phase:

    native_memory_daemon prepare /canonical/probe-root

It leaves the newly registered owner Stopped at generation zero, closes the original CognitiveStore, and uses the production preparation owner to initialize the Evidence image. It retains unsigned Evidence facts in evidence-image.json. It generates no Evidence signing key or trust file. An independently held recovery authority must issue the corresponding V4 frontier and trust file outside the Agent-owned roots before running:

    native_memory_daemon run /canonical/probe-root MODEL_CONFIG SOURCE_DOCUMENT ANCHOR_SHA256 RECOVERY_FRONTIER RECOVERY_TRUST

Run takes the original Stopped-to-Starting transition, preserves spawn generation one, and checks the supplied recovery authority before opening the mutable Memory writer. Agentd run repeats its own admission. The example's controlled Cognitive authority, typed Memory owner, original source/withdrawal checks, and non-production qualification status are unchanged. Its existing abort cleanup is not a graceful-drain or complete continuation-join proof.
