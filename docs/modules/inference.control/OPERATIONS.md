# Inference journal operations

These procedures operate the source interfaces described in
[WRITER_BOUNDARIES.md](WRITER_BOUNDARIES.md). They do not record a successful
deployment. Use the selected host's validated limits, current trust material,
real provider/vault contracts and exact candidate execution receipts.

## 1. Establish the journal identity

Record the absolute journal path, request IDs, source commit/tree, host profile
and responsible owner before maintenance. The journal belongs to one durable
writer. Existing records determine whether an effect might have been dispatched;
a client timeout does not change that fact.

Keep the journal and its referenced content-addressed files in the private
storage location selected for that deployment. Do not copy just the active file
and assume it is a complete checkpoint backup. Preserve the paths and references
required by the checkpoint, together with file modes and the matching generation.

## 2. Select capacity and response budgets

The worker, recovery and maintenance CLIs expose the same five flags:

| Flag | Default | Source bound |
| --- | ---: | --- |
| `--writer-ordinary-capacity` | 256 | Positive; queue total at most 65536 |
| `--writer-terminal-capacity` | 64 | Positive; shares the queue-total bound |
| `--writer-record-observation-capacity` | 1024 | Positive; at most 65536 |
| `--writer-reply-timeout-ms` | 30000 | Positive; at most one hour |
| `--writer-shutdown-timeout-ms` | 30000 | Positive; at most one hour |

Evaluate the declared profile with `python3 scripts/hepta_inference_capacity.py PROFILE.json`.
Retain its assumptions and check them against actual disk, scheduling, lifecycle
burst and provider/vault behavior. A passing planning calculation is not a
measured service bound. Increasing a queue does not increase execution authority
or resolve an indeterminate request.

## 3. Transfer ownership for standalone commands

The standalone maintenance and recovery tools open the real journal and acquire
its exclusive owner lock. They are not concurrent remote status clients.
For an existing worker, seal admission, await its accepted commands and the real
writer's exit, then perform the controlled ownership handoff. A shutdown timeout
does not prove lock release. Preserve the running owner and investigate its
blocked storage operation rather than starting another owner or deleting locks.

Use an existing, verified path for inspection. The underlying open operation can
create a missing journal; a typo must not become a new empty record of truth.

## 4. Inspect serialized state

With the ownership handoff complete, the built executable accepts:

```text
hepta-infer-maintenance status --journal /absolute/path/journal
```

Retain the command result and source identity. `status` obtains serialized
metrics and shuts down the temporary owner. Live `published_metrics` and
`published_record` are immutable monitoring caches; missing, old or evicted
observations do not establish current durable state.

## 5. Crash-safe checkpoint and archive maintenance

The maintenance executable accepts:

```text
hepta-infer-maintenance compact --journal /absolute/path/journal
```

Retain archive/checkpoint paths, digests, generation and the full command result.
The current implementation supports native-only histories. Capture/material
histories fail before compaction writes; do not erase those record types to make
maintenance succeed. A possibly dispatched request remains held until valid
terminal reconciliation or explicit signed retirement.

The active journal bound is 67108864 bytes. Native maintenance preserves
headroom for pending records and installs a content-addressed checkpoint only
after its required archive/checkpoint work. Reopen checks the referenced content.
The two explicit ignored history measurements cover append/recovery growth and
multiple compaction generations; their actual workload and platform must appear
in any performance claim.

### Expired encrypted output references

A compact receipt can identify expired encrypted references for the vault owner.
It does not delete the object or prove deletion. Correlate each reference with
the actual vault's deletion acknowledgement and retained audit evidence.
Historical reference metadata does not renew decryption or plaintext-delivery
authority. The proposed one-hour deletion objective remains unqualified until
a deployed vault and its confirmation path are exercised.

## 6. Reconcile an indeterminate execution

Obtain the provider's actual terminal/usage evidence and a fresh signed recovery
receipt for the exact historical execution identity. Preserve unknown usage as
unknown; estimates cannot become observed provider facts.

```text
hepta-infer-recovery reconcile --journal /absolute/path/journal --trust-store /absolute/path/trust.json --execution-authority-bundle /absolute/path/execution.json --evidence /absolute/path/reconciliation.json
```

The input documents are bounded private JSON. The original signed execution
bundle is verified for historical recovery identity; the recovery evidence must
be currently valid, including when the queued command reaches the durable
writer. Its own authorization can remain fresh after the old dispatch lease has
expired. Verify the resulting exact record and retain the command result.
A failed or lost reply does not authorize resubmitting the provider effect.

## 7. Retire through the signed control path

When policy calls for explicit retirement, use two distinct valid operator
signatures bound to the request, dispatch commitment and current record revision:

```text
hepta-infer-recovery retire --journal /absolute/path/journal --trust-store /absolute/path/trust.json --execution-authority-bundle /absolute/path/execution.json --evidence /absolute/path/retirement.json
```

A stale revision, invalid signature or expired evidence is rejected. This is an
audited state transition, not proof of successful provider completion or actual
usage. The tool exposes no force-release mode.

## 8. Key rotation and revocation

Distribute current trusted keys through the selected authority's controlled
configuration path. Preserve historical execution identity while using valid
current recovery keys and exact evidence windows. Keep execution, output-data,
reconciliation and retirement purposes distinct. Clock, epoch, revision and
purpose failures must be investigated at their actual boundary.

A burst of verification failures does not justify disabling signature checks,
editing journal commitments or extending a signed expiry locally. Retain stable
error categories and relevant IDs; vault/provider free-text errors may contain
protected data and must not be copied into durable records or shared logs.

## 9. Observe the proposed service policy

[SLO_ALERTS.json](SLO_ALERTS.json) defines candidate objectives and runbook links.
It installs no telemetry exporter, alert receiver or automatic remediation.
Qualify metric export, observation age/eviction behavior, alert delivery,
indeterminate-resolution timelines and the selected workload before claiming an
objective is achieved. Actor apply time includes the full command; it is not an
isolated fsync, provider-latency or publication measurement.

## 10. Corruption or permission failure

Stop new admission, preserve the exact files and failure evidence, and establish
whether the existing owner still holds its lock. Reopen/maintenance failures from
a digest mismatch, oversized or nonregular file, unsupported mixed history or
private-file permissions are explicit failures. Avoid truncation, hand editing,
blind effect replay and replacing the journal with an empty file.

On Unix, native checkpoint/archive reads use one bounded no-follow descriptor
and reject multiple links and group/other permissions. Do not extrapolate those
checks into an unmeasured Windows guarantee. Reconstruct a consistent backup
generation on an isolated path, verify its references, and qualify recovery
before handing it to the actual worker. Retain unsuccessful recovery attempts.

Plaintext discovered in a protected-output artifact is a security incident.
Preserve access-controlled evidence, stop the affected delivery path and correct
the cause. Digest-only or quarantined terminal facts are not permission to
redistribute the underlying output.

## Qualification records still required

Full source-head and prospective-merge gates, real process-kill and disk-fault
tests, current private-file/vault boundaries and exact source pins must accompany
the candidate. A real provider-compatible endpoint, output vault with deletion
confirmation, selected host pressure/failure qualification, telemetry delivery
and independent semantic/security review remain separate execution obligations.
Operator acceptance, canary activation and release require those results.
