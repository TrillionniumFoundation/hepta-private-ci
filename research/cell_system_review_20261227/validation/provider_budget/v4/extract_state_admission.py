import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "provider-budget-v4-lock"
MODULE = SOURCE / "codex-rs/hepta-agentd/src"
state_path = MODULE / "state.rs"
original = state_path.read_text()
start_marker = "        let policy_now = self.require_current_run_start(record)?;\n"
end_marker = "\n    }\n\n    /// Revalidate a durable run-start record"
assert original.count(start_marker) == 1
start = original.index(start_marker)
end = original.index(end_marker, start)
body = original[start:end]
signature = """    pub(super) fn admit_prepared_canonical_intelligence(
        &self,
        record: &RunStartRecordV1,
        intuition_product: Option<crate::AgentdIntuitionProductInvocationV1>,
        intuition_request: codex_hepta_intuition::CalibratedDecisionRequestV1,
        episode_id: StableId,
        run_snapshot_digest: Digest32,
        outcome: crate::AgentdIntelligenceProductOutcomeV1,
    ) -> Result<Option<crate::intuition_policy_service::CanonicalIntuitionAdmissionV2>, AgentdError>
    {
"""
lock = "                let mut runs = self.runs.lock().map_err(poisoned_state)?;\n"
assert body.count(lock) == 1
observer = """                #[cfg(test)]
                test_support::observe_wait(self, &prepared, authenticated_intuition.as_ref());
"""
observed_body = body.replace(lock, observer + lock, 1)
assert observed_body.replace(observer, "", 1) == body
new_module = """//! Final canonical admission retains the committed policy receipt on failure.

use super::*;

impl AgentdState {
""" + signature + observed_body + "\n    }\n}\n\n" + """#[cfg(test)]
#[path = "state_canonical_admission_test_support.rs"]
pub(crate) mod test_support;
"""
caller = """        self.admit_prepared_canonical_intelligence(
            record,
            intuition_product,
            intuition_request,
            episode_id,
            run_snapshot_digest,
            outcome,
        )"""
updated = original[:start] + caller + original[end:]
module_marker = '#[path = "state_control.rs"]\nmod control;\n'
module_insert = """
#[path = "state_canonical_admission.rs"]
mod canonical_admission;

#[cfg(test)]
pub(crate) use canonical_admission::test_support as canonical_admission_test_support;
"""
assert updated.count(module_marker) == 1
updated = updated.replace(module_marker, module_marker + module_insert, 1)
field = "    runs: Mutex<AgentRunCoordinator>,\n"
assert updated.count(field) == 1
updated = updated.replace(field, field + """    #[cfg(test)]
    canonical_admission_wait: Mutex<Option<canonical_admission_test_support::WaitObserver>>,
""", 1)
initializer = "            runs: Mutex::new(run_coordinator),\n"
assert updated.count(initializer) == 1
updated = updated.replace(initializer, initializer + """            #[cfg(test)]
            canonical_admission_wait: Mutex::new(None),
""", 1)
state_path.write_text(updated)
(MODULE / "state_canonical_admission.rs").write_text(new_module)
receipt = {
    "schema": "hepta.canonical-admission.mechanical-extraction.v1",
    "production_body_exact_after_removing_cfg_test_observer": True,
    "body_bytes": len(body.encode()),
    "body_sha256": hashlib.sha256(body.encode()).hexdigest(),
    "before_state_sha256": hashlib.sha256(original.encode()).hexdigest(),
    "after_state_sha256": hashlib.sha256(updated.encode()).hexdigest(),
    "new_module_sha256": hashlib.sha256(new_module.encode()).hexdigest(),
    "production_call_count_in_state": updated.count("self.admit_prepared_canonical_intelligence("),
    "production_behavior_changed": False,
    "cfg_test_only_changes": ["per-state observer slot", "WouldBlock observation before actual lock"],
    "rust_compile_or_tests_executed": False,
}
(ROOT / "provider-budget-v4-validation/ADMISSION_EXTRACTION.json").write_text(
    json.dumps(receipt, indent=2) + "\n"
)
(ROOT / "provider-budget-v4-validation/ADMISSION_BODY_BEFORE.txt").write_text(body)
print(json.dumps(receipt, indent=2))
