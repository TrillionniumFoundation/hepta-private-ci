import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULE = ROOT / "provider-budget-v4-lock/codex-rs/hepta-agentd/src"
path = MODULE / "intelligence_product_tests.rs"
original = path.read_text()
start = original.index("fn fixture_with_owners(owners: Vec<OwnerBindingV1>) -> Fixture {\n")
end = original.index('\n#[cfg(feature = "qualification-legacy-learning-write")]\n#[tokio::test', start)
function = original[start:end]
prefix = """fn fixture_with_owners(owners: Vec<OwnerBindingV1>) -> Fixture {
    let profile = objective_profile();
    let envelope = objective_envelope();
    let objective_context = objective_context(&profile, &envelope);
"""
assert function.startswith(prefix)
new_prefix = """struct ObjectiveFixture {
    profile: ObjectiveAdmissionProfileV1,
    envelope: ObjectiveSourceEnvelopeV1,
    objective_context: ObjectiveAdmissionContextV1,
    run_id: StableId,
    authority_epoch: u64,
    body_generation: u64,
}

fn fixture_with_owners(owners: Vec<OwnerBindingV1>) -> Fixture {
    let profile = objective_profile();
    let envelope = objective_envelope();
    let objective_context = objective_context(&profile, &envelope);
    fixture_for_objective(owners, ObjectiveFixture {
        profile,
        envelope,
        objective_context,
        run_id: id("run:agentd-intelligence"),
        authority_epoch: 11,
        body_generation: 7,
    })
}

fn fixture_for_objective(owners: Vec<OwnerBindingV1>, binding: ObjectiveFixture) -> Fixture {
    let ObjectiveFixture {
        profile,
        envelope,
        objective_context,
        run_id,
        authority_epoch,
        body_generation,
    } = binding;
"""
body = function[len(prefix):]
changes = [
    ("generation(7)", "generation(body_generation)", 4),
    ("policy_generation: 7,", "policy_generation: body_generation,", 1),
    ("generation: 7,", "generation: body_generation,", 2),
    ("authority_epoch: 11,", "authority_epoch,", 1),
    ('decision_id: id("run:agentd-intelligence"),', 'decision_id: run_id.clone(),', 1),
    ('run_id: id("run:agentd-intelligence"),', 'run_id,', 1),
]
for old, new, count in changes:
    assert body.count(old) == count, (old, body.count(old), count)
    body = body.replace(old, new)
updated = original[:start] + new_prefix + body + original[end:]
updated += """
#[path = "intelligence_published_fixture_tests.rs"]
mod published_fixture;
pub(crate) use published_fixture::PreparedPublishedFixture;
pub(crate) use published_fixture::prepare_published_fixture;
"""
path.write_text(updated)
parent = MODULE / "intelligence_product.rs"
p = parent.read_text()
marker = "#[cfg(test)]\npub(crate) use tests::unprepared_invocation_fixture;\n"
assert p.count(marker) == 1
p = p.replace(marker, marker + """
#[cfg(test)]
pub(crate) use tests::PreparedPublishedFixture;
#[cfg(test)]
pub(crate) use tests::prepare_published_fixture;
""", 1)
parent.write_text(p)
report = {
    "schema": "hepta.published-objective-test-fixture-refactor.v1",
    "before_sha256": hashlib.sha256(original.encode()).hexdigest(),
    "after_sha256": hashlib.sha256(updated.encode()).hexdigest(),
    "default_original_fixture_values_preserved": True,
    "parameterized_bindings": [old for old, _, _ in changes],
    "production_owner_implementations_changed": False,
    "rust_compile_or_tests_executed": False,
}
(ROOT / "provider-budget-v4-validation/FIXTURE_REFACTOR.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
