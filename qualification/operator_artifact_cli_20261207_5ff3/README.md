# Native publication and independent CLI cold-parent recovery

## Concrete boundary

The original native operator previously wrote a trained candidate and a strict
journal, but did not publish it through the Artifact owner. Its source-only cold
CLI restored the original Memory permission, and the prior ACK-recovery API was
qualified only in a new scope of the same process.

This complete stack adds two explicit commands. `--publish-completed-artifact`
reopens the original strict journal and actual Memory owners, previews the exact
completion under original Replay, releases Memory locks, and provisions a fresh
same-user Artifact issuer. It publishes the exact configured generation-one
baseline and the original completed generation-two candidate. It retains the
original signed request, actual durable ACK and an independent CAS frontier.

`--read-current-parent` runs in a fresh process. It requires explicit original
configuration, candidate, publication-descriptor and exact CURRENT pins, plus
artifact ID, cell ID, generation and frozen successor-work identity. It opens
the original source/clock/registry/custody, reads the actual current policies, and
reconstructs the publication only through the real owner's checkpoint and ACK.
It enters the existing bounded parent callback with fresh source, CURRENT,
signature, full-ancestor and withdrawal checks. The original signed request is
only lookup data; it cannot manufacture a Published value.

The cold path never reads the retained signing key or issues a signature, grant,
ModelUpdate or publication. The fresh publication path is explicitly an issuance
operation under the existing same-user host trust profile. Its writer lifetime
is bounded to 300 seconds; the original operator Replay lifetime is unchanged.
A pending or ambiguous original publication frontier refuses recovery.

The independent floor pins original authority, the retained signed minimum head
and the actual withdrawal snapshot receipt. A newly recorded artifact is not a
global model election. The caller's selected candidate and its exact CURRENT pin
remain separate. The store protects against local rollback relative to retained
custody, not coordinated whole-host rollback or a malicious custody owner.

## Real native regression

One native producer process captured six synthetic local-provider responses and
performed one authorized strict fit. It exited. A separate publication process
performed exactly two Artifact publications and one warm checked parent read.
Three further independent processes recovered the same generation-two parent.
No Published handle, Memory object, issuer key or old process survived into a
cold consumer.

The test refused three wrong selection/current/descriptor pins, then modified a
signature while explicitly selecting the changed descriptor's new hash; the
actual owner refused it as RequestMismatch. It withheld the original Artifact
floor file, original writer-fence file and original Memory current-cut file, one
at a time. Each cold process refused, and none created a replacement.

Withholding the actual candidate ACK refused with "original publication has no
durable acknowledgement"; no implicit ACK completion or republish occurred.
Restoring the original files allowed another cold read. The read-only cases
left the Artifact floor, original authority and signed descriptor unchanged.

The test then used the actual withdrawal owner to append the baseline dataset
withdrawal and durably advance its independent floor. A new cold consumer failed
with the exact Manifest(WithdrawnDataset) result. It separately revoked the
actual original Memory policy; the next process failed with "shared use
unavailable". The original training journal, witness, Memory/model authority
registry and historical signed publication descriptor stayed unchanged.

## Exact qualification

`just test --locked --offline -p codex-hepta-infer-worker-host --test
native_operator_artifact_restore --test-threads 1 --retries 0`

Nextest 08dd824c-0c8e-432a-95bc-ddf4a3ac5020: **1/1 PASS**, 24.771 seconds.
Whole runner including compilation: 34,465,078,875 ns. The first attempt was a
compile-only mismatch at the typed callback join; it ran no test, fit or provider
call. Its source/log identity and failure are retained. Total for this stage:
six synthetic native provider observations and one fit, not two quality samples.

Tested codex-rs tree: c01aa7bed70d58e0670bced641cae4ec6483ffbb.
Formatted tree: 70fdb90336afc7bcf0838dc7bd7c2286d8e1ee55.
Actual operator binary: 93e3247608fb53db7c06de29597953fd157afc306d8ea2e6b27d796e46b53886.
The separately retained native Codex driver binary is recorded in verification;
it is the prior qualified driver, not an alleged fresh rebuild of every crate.

Scoped just fix and just fmt returned zero. No test reran after style, following
AGENTS. Every new Rust file is under 500 lines. This is the calibrated Mac
projection and named integration target; it is not an upstream full-tree,
whole-repository, Bazel-build or deployed-production qualification.

A direct dependency on the existing local hepta-learning-artifacts crate was
added. The mandatory Bazel lock update is still pending at this checkpoint:
attempt 1 was cancelled during download; attempt 2 downloaded Bazel 9.0.0, then
hit its process deadline while resolving modules; attempt 3 runs the same real
command using the cached official binary. No failed gate is marked passed.

The reviewed stack is split into original-training/descriptor plumbing,
Artifact owner and independent custody, CLI integration, and native regression.
The qualification applies only to the complete stack.

## Model identity and timing

The actual candidate payload is 665 bytes with SHA256
44b43c21245c8c3e548cd4e65d909cfaf11907a6860a4b27fa1794d834113658.
Its cell is cell-artifact-cold, generation 2, action binding
bf4a607ea5d47c4d861b3189ec04065a1927993e19c0a199ff0705deca708769.
The retained descriptor SHA256 is
f4caca8eaf48e849bdb7e9244829ce9860aa5626521577851e7f9ee883b9d0a2.
These digests identify this run; changed scope IDs alone can change bytes and
are not evidence of improved model quality.

Cold process internal boundary times were 1,474,628,375 / 1,717,571,041 /
1,905,899,250 ns, including original-file reads, owner opening, ACK recovery,
Memory entry and boundary receipts, excluding final result-file writing.
The first cold parent callback wrapper was 282,322,417 ns and is nested inside
the first process interval. The warm wrapper was 307,357,417 ns. These intervals
cannot be added or attributed to one signature or disk operation.

## Remaining work and present status

The CLI now recovers and reads the actual current parent; it does not yet execute
a fresh native batch with a new ModelUpdate and publish generation 3. The prior
library-only dual-purpose regression is a separate result. Long-lived ParentUse
needs a new explicit authorization contract: historical training legitimacy must
remain distinct from current permission to use a derived model. This stack does
not extend old TTLs, edit journals or relabel Replay as Evaluation.

This is a same-user synthetic fixture. There is no independent user B, prospective
quality claim, model adoption, Evaluation-purpose lease, FinalUse, reward
settlement or foundation-model election. The test's ancestor is withdrawn and
its source is revoked; its short-lived original grants are now historical.
The archive is evidence of the observed boundary, not current usage permission.
