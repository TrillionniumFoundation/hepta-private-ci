# G3 review boundaries and invariants

This work connects explicit, process-local model adoption to the next canonical ObjectiveStart invocation. It does not install a default production provider, grant production authority, apply a governed parameter proposal, or prove policy improvement.

## Ownership and linearization

The configured IntuitionPolicyLearningSink remains the sole ledger writer. AgentdIntuitionPolicyOwnerV1 adds one process-local selection state, not a second writer. A second selection owner cannot attach to the same learning sink. Hosts and their pins remain immutable.

The lock order is learning writer, then selection. Snapshot and CAS use this order. No lock guard crosses a Memory or model await. Native model/source/registry checks run before selection admission; the final qualification, dataset and readiness checks run while holding the actual learning writer. This serializes policy selection with product Decision append. It is not a transaction across Memory grants, the artifact registry, Fleet readiness and the ledger.

A revision token binds the owner identity, revision counter, policy generation and model digest. Adoption requires the exact expected prior token, exact successor generation, a different matching resident model digest, the same learning Arc, the original prepared host binding, and the original independent qualification. The observed race submitted two actual typed adoption commands: one succeeded and the other returned stale policy revision.

Every product host commit checks its actual host identity against the selected host while holding the learning writer. A prepared old host can commit before the CAS, but the same retained Arc cannot commit after it. Neither a stale snapshot nor a new equivalent host manufactures current selection.

## Raw Decision ingress regression

The first regression demonstrated a real bypass: after gen2 adoption, the typed compatibility Decision request still appended the unmodified, originally signed Decision from an old prepared request. Both recorded nextest retries returned success and changed the ledger/witness bytes.

The repair refuses raw Decision append when a policy selection owner is explicitly configured. The check executes in the existing learning-writer critical section. That request shape cannot establish the selected model generation, so it must use the prepared product owner. Compositions without a selection owner retain the original compatibility behavior.

HistoricalDecision remains a read-only path. The final integration test passes the original predecessor, Decision and exact original evidence, recovers the previously acknowledged append as IdempotentReplay, and checks that ledger/witness bytes remain unchanged. The rejected raw append also leaves the journal, records and selected revision/generation unchanged.

## Training coverage

Canonical Decisions retain the complete read/abstain candidate set, but an abstain disposition has no ProductionDecision row to pair with a terminal target. The legacy dense profile therefore cannot fit canonical read-only history without inventing an abstain sample. The observed legacy failure remains a required negative case.

TerminalCellSubsetProfileV1 is an explicit separate profile. It binds both the complete original action set and the trained subset under a new digest domain. V1 retains its original digest domain, bytes and dense fitting behavior.

Original Decision, Outcome, complete-candidate, signed-ledger, unit, time and dataset checks still cover the complete records before sample filtering. Complete source-relation signatures are separately verified over the original dataset before fitting or publication; they are not narrowed to the subset. Subset fitting uses only real paired terminal Outcomes. Empty, duplicate and foreign subsets fail; a requested action without real samples fails strict fitting. Tests compare legacy full coverage and explicit full coverage over the same complete owner records, and separately verify each genuinely observed subset.

The learned read-only model contains one cell whose actual observed terminal target is ONE. No abstain target is synthesized. Native prediction for an uncovered cell returns typed UncoveredCell and preserves the otherwise usable resident model. An existing configured abstain rule is not described as a learned prediction.

## Actual canonical/native execution

The fixture admits an authenticated canonical ObjectiveStart, runs the existing seven owner algorithms, commits one product Decision, retrieves the original from the same owner, and executes the source-built native CLI. An independent exact-output observer records a real terminal Outcome from that execution.

Credit, dataset freeze, signed replay binding, subset fit, artifact publication, actual payload/registry loading and prediction use the real owner implementations. Publication and loading do not advance policy selection.

After explicit CAS, a second authenticated canonical ObjectiveStart calls the async provider, which uses the actual resident-model Predict request. The read value changes from configured baseline raw 17 to learned Q32 raw 4294967296 (ONE); the recorded generation changes from 1 to 2 and the model digest matches the selected actual artifact. Those numerical values enter the new canonical scoring commitments before the original independent role signatures are created.

The same second run is consumed by the native executor. One physical provider request and a separately signed censored Outcome are observed. The text response is controlled by the local mock provider; no external-model quality gain or changed physical action is inferred from this fixture.

Cancellation before physical execution produces no provider send or signed Outcome. Independent observer rejection permits the physical result but produces no signed Outcome. Both retain revision 0 and no learned model selection.

## Historical and authority limits

Selection retains only the latest successful handoff and its exact original admission time and prepared qualification. This supports a process-local readback; it is not a durable archive. Restart loses the selection fact and resident model handles. Existing durable Outcome/Decision recovery does not depend on pretending that this cache is durable.

Cancelling a producer future does not cancel an already admitted owner operation. Global owner readiness/cancellation is checked at admission; an observed post-operation readiness change retains a historical adoption receipt and grants no new use. No atomic cross-store readiness transaction is claimed.

The model prediction continues to report learned=true, synthetic=true and AuthorityPosture::DENY_ALL. The credentials, calibration/qualification, seven-owner bindings and exact-output oracle are controlled local fixtures. No live service or new production qualification is enabled.

The governed ParameterPlasticityProductReceipt path remains a proposal record with RequiresIndependentAcceptance and DENY_ALL. It is not an applied weight update. Ordinary production provider installation, independent non-fixture model evaluation, positive governed parameter adoption, durable version recovery, full-cost useful-work accounting and general foundation-model claims remain separate open work.

## Gate and source evidence

The final scoped test command is just test -p codex-hepta-agentd -p codex-hepta-infer-worker-host -p codex-hepta-bellman-operator. It reports 571 passed and 6 skipped. The executed JUnit has 571 suite-qualified test cases; two unqualified names recur across suites, so counting only function names incorrectly yields 569. The evidence records that enumeration correction.

All earlier compile and runtime failures remain raw artifacts. The source-built G3 CLI is distinguished from the G1 CLI used in intermediate development attempts. The second G3 build completed against the repaired source and returned the same CLI bytes as the first G3 build; the repaired Agentd owner executes in the separately built integration binary.

The standard scoped fix and unchanged just fmt run after the final test gate. Their exact before/after patches and source bindings are reviewed and retained. No Rust tests run after that formatting phase.
