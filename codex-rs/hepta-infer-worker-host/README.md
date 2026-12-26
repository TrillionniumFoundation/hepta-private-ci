# Native worker observation export

The existing native worker accepts an optional
`--capture-native-turn-record ABSOLUTE_NEW_FILE` argument. Capture remains off
when the argument is absent. It records this worker's own completed invocation;
it does not intercept another agent.

The destination must have an existing canonical parent directory owned by the
caller with mode `0700`. The resulting file is private (`0600`). Existing files
and symlinks are refused before inference, and final publication also refuses a
destination created concurrently. The caller must keep its private directory
stable. The device/inode recheck does not provide full directory-descriptor
isolation against a malicious process with the same UID.

Capture cannot be combined with context retrieval or any intelligence-run
argument. Only a fresh, successful, durably settled native observation can be
exported. Reopening a completed journal does not recreate that observation. The
complete serialized record must fit the existing 64 KiB bound; an accepted
prompt or a completed inference can still exceed this export bound.

Standard output retains the original model-result JSON. A successful export adds
only a metadata receipt to standard error, including the path, byte count and
digests. Export errors return a nonzero exit status. In particular, a directory
sync error after publication can leave a complete file without a success receipt.
Do not automatically rerun inference or delete a file of uncertain identity.

This local operator opt-in grants no Memory write, sharing, Replay, training,
adoption or reward authority. A stored file is a record, not a restorable private
`NativeObservedTurnV1` capability. Its provider response is not a correctness
label or proof of a complete tool trajectory. A production Memory importer needs
its own owner authorization and recovery contract.

## Controlled neural Agentd receiver (Linux)

`hepta-neural-agentd` composes the existing selected neural owner with Agentd. It
accepts an explicit `--host-format cell-v2` or `--host-format owner-v2`, together
with `--host-config ABSOLUTE_FILE` and `--host-config-sha256 NONZERO_SHA256`.
The Cell form uses the strict outer Cell-v2 contract and the current inner
owner-v2 contract, including its runtime snapshot. It retains the selected
parameter file, fixed material roster, dependency closure, original bootstrap,
FinalUse claim and durable inference owner checks.

Trusted process startup must also supply both
`--evidence-recovery-frontier-file ABSOLUTE_FILE` and
`--evidence-recovery-frontier-trust-file ABSOLUTE_FILE`. These are independent
operator inputs, never fields or authority inferred from a Cell artifact.
This receiver selects the explicit V4 recovery entry and its provider-inclusive
V3 snapshot. The default Agentd entry retains its existing authentication policy.
Both are mandatory even for a new host process. Duplicate arguments, missing
values, relative paths, unknown arguments and finite Root Notes profile flags
are rejected. This receiver serves the ordinary Full profile; it does not
replace the Root Notes launch and handoff path.

The existing Fleet/Agentd environment must already identify a registered agent
in the required Starting generation, with its exact home, run and workspace
paths. The receiver uses the original configuration loader and writer lock. It
does not register an agent, issue a grant, manufacture a recovery checkpoint or
select a trusted issuer. The original recovery preflight runs before host
preparation can open the FinalUse or durable inference owner.

Optional original startup inputs are `--evidence-trust-file ABSOLUTE_FILE`, the
pair `--authbus-trust-file ABSOLUTE_FILE` and
`--authbus-checkpoint-file ABSOLUTE_FILE`, and
`--objective-profile-file ABSOLUTE_FILE`. An objective profile requires the
explicit AuthBus pair. Evidence recovery signer trust is still independently
required; none of these optional inputs replaces it.

The original arg0 helper dispatch runs before daemon arguments or environment
are inspected. After a prepared host enters the original Agentd run loop, both
successful and failed run results are followed by an awaited session shutdown.
A shutdown error remains a nonzero result. Process termination or panic is not
a successful unload acknowledgement.

Recovery preflight and bounded outer input decoding precede the library's
shared 120-second preparation window. The window covers its queue, original
bootstrap checks, material scanning, owner opening and model loading. Deadline
checks are cooperative around blocking file operations; they do not promise to
interrupt a blocked kernel read at exactly 120 seconds.

Accepting a host format does not establish product qualification or a complete
update, inference, reward or rollback loop. The host must still satisfy the
original independent authorization, recovery, runtime and selected-model gates.
