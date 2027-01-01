//! Explicit synthetic authorities around the real fixed heads and durable owners.
use std::collections::BTreeMap;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;

use super::super::comparison::support as pair;
use super::Fixture;
use super::digest;
use super::id;
use crate::HcsnAuthoredStoppingIntentV1;
use crate::HcsnAuthoredStoppingRequestV1;
use crate::HcsnLatticeProfileV1;
use crate::HcsnThreeStepProfileV1;
use crate::NativeTerminalDecisionV1;
use crate::hcsn_authored_stopping_intent_digest_v1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::candidate_ids_digest_v2;
use codex_hepta_learning_ledger::candidate_order_digest_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_neuron::HcsnLatticeStoppingHeadV1;
use codex_hepta_neuron::HcsnThreeStepStoppingHeadV1;
use codex_hepta_types::Digest32;

pub(crate) fn objective() -> Digest32 {
    HcsnThreeStepStoppingHeadV1::load(pair::BASELINE, Digest32::of_bytes(pair::BASELINE))
        .expect("actual baseline")
        .objective_digest()
}
pub(crate) fn baseline(f: &mut Fixture) -> pair::Publication {
    let head =
        HcsnThreeStepStoppingHeadV1::load(pair::BASELINE, Digest32::of_bytes(pair::BASELINE))
            .expect("baseline");
    let p = HcsnThreeStepProfileV1::native_exact(&head).expect("profile");
    let manifest = pair::manifest(
        "authored-baseline",
        ArtifactKind::Parameters,
        pair::BASELINE,
        [
            p.schema,
            p.runtime,
            p.device,
            p.objective,
            p.compatibility,
            p.normalization,
            p.authoring_code,
            p.theory,
        ],
    );
    pair::commit(f, pair::BASELINE, manifest, 1)
}
pub(crate) fn intent(f: &Fixture, baseline: &pair::Publication) -> HcsnAuthoredStoppingIntentV1 {
    let head =
        HcsnLatticeStoppingHeadV1::load(pair::CANDIDATE, Digest32::of_bytes(pair::CANDIDATE))
            .expect("candidate");
    let p = HcsnLatticeProfileV1::native_exact(&head).expect("profile");
    let mut manifest = pair::manifest(
        "authored-candidate",
        ArtifactKind::Parameters,
        pair::CANDIDATE,
        [
            p.schema,
            p.runtime,
            p.device,
            p.objective,
            p.compatibility,
            p.normalization,
            p.authoring_code,
            p.theory,
        ],
    );
    manifest.generation = baseline.manifest.generation.next().expect("successor");
    manifest.predecessor_ids = vec![baseline.manifest.artifact_id.clone()];
    manifest.rollback_predecessor = Some(baseline.manifest.artifact_id.clone());
    let mut decision =
        crate::intuition_policy::shared_terminal_runtime_tests::support::decision("authored-task");
    decision.objective_digest = p.objective;
    decision.candidate_ids = vec![
        baseline.manifest.artifact_id.clone(),
        manifest.artifact_id.clone(),
        id("abstain"),
    ];
    decision.selected_candidate_id = manifest.artifact_id.clone();
    decision.completeness.candidate_count = 3;
    decision.completeness.candidates_digest = candidate_ids_digest_v2(&decision.candidate_ids);
    decision.completeness.canonical_order_digest =
        candidate_order_digest_v2(&decision.candidate_ids);
    let evidence = f.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).expect("fixture placeholder"),
    );
    let mut intent = HcsnAuthoredStoppingIntentV1 {
        expected_ledger_binding: digest("native-ledger-binding"),
        original_decision: NativeTerminalDecisionV1 {
            predecessor: Digest32::ZERO,
            decision,
            evidence,
        },
        baseline_manifest: baseline.manifest.clone(),
        publication: pair::prepare_request(f, pair::CANDIDATE, manifest, 2),
    };
    sign(f, &mut intent);
    intent
}
pub(crate) fn sign(f: &Fixture, intent: &mut HcsnAuthoredStoppingIntentV1) {
    sign_until(
        f,
        intent,
        crate::authbus_ingress::now_ms().expect("clock") + 20_000,
    );
}
pub(crate) fn sign_until(f: &Fixture, intent: &mut HcsnAuthoredStoppingIntentV1, expires_at: u64) {
    intent.original_decision.decision.support_digest =
        hcsn_authored_stopping_intent_digest_v1(intent).expect("exact authored intent");
    intent.original_decision.evidence = f.signing.sign_until(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&intent.original_decision.decision).expect("exact Decision"),
        expires_at,
    );
}
pub(crate) fn append(f: &Fixture, intent: &HcsnAuthoredStoppingIntentV1) -> AppendReceipt {
    let o = &intent.original_decision;
    f.learning
        .with_writer(|w| {
            w.append_decision(
                o.predecessor,
                o.decision.clone(),
                &o.evidence,
                crate::authbus_ingress::now_ms().expect("native append clock"),
            )
        })
        .expect("same writer")
        .expect("actual Generator ACK")
}
pub(crate) fn request(
    intent: &HcsnAuthoredStoppingIntentV1,
    baseline: &pair::Publication,
) -> HcsnAuthoredStoppingRequestV1 {
    HcsnAuthoredStoppingRequestV1 {
        intent: intent.clone(),
        baseline_snapshot: File::open(&baseline.snapshot).expect("baseline registry"),
        baseline_payload: File::open(&baseline.payload).expect("baseline payload"),
    }
}
pub(crate) fn snapshot(root: &Path, head: Digest32) -> PathBuf {
    std::fs::read_dir(root.join("artifacts/registries"))
        .expect("registries")
        .map(|p| p.expect("entry").path())
        .find(|p| {
            p.file_name()
                .expect("name")
                .to_string_lossy()
                .starts_with(&format!("{head}-"))
        })
        .expect("actual registry snapshot")
}
pub(crate) fn files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    fn walk(root: &Path, path: &Path, result: &mut BTreeMap<PathBuf, Vec<u8>>) {
        for e in std::fs::read_dir(path).expect("owned directory") {
            let e = e.expect("entry");
            let p = e.path();
            if e.file_type().expect("type").is_dir() {
                walk(root, &p, result);
            } else {
                let relative = p.strip_prefix(root).expect("owned").to_path_buf();
                let bytes = if relative == Path::new("writer/owner.lock") {
                    // This sole-writer fence has no payload. Preserve its entry
                    // and verify exact emptiness without a competing range read.
                    let metadata = std::fs::symlink_metadata(&p).expect("owner fence metadata");
                    assert!(metadata.is_file() && !metadata.file_type().is_symlink());
                    assert_eq!(metadata.len(), 0, "fixture owner fence must remain empty");
                    Vec::new()
                } else {
                    std::fs::read(p).expect("bytes")
                };
                result.insert(relative, bytes);
            }
        }
    }
    let mut result = BTreeMap::new();
    walk(root, root, &mut result);
    result
}

pub(crate) fn learning_files(
    root: &Path,
    learning: &crate::IntuitionPolicyLearningSink,
) -> BTreeMap<PathBuf, Vec<u8>> {
    let actual = std::fs::read_dir(root)
        .expect("original learning directory")
        .map(|entry| {
            let entry = entry.expect("original learning entry");
            let kind = entry.file_type().expect("original learning type");
            assert!(
                kind.is_file() && !kind.is_symlink(),
                "original regular learning file"
            );
            entry.file_name()
        })
        .collect::<std::collections::BTreeSet<_>>();
    let expected = ["ledger", "witness"]
        .into_iter()
        .map(std::ffi::OsString::from)
        .collect::<std::collections::BTreeSet<_>>();
    assert_eq!(
        actual, expected,
        "all original learning files remain present"
    );
    let (ledger, witness) = learning
        .with_writer(codex_hepta_learning_ledger::LedgerWriter::durable_bytes_for_qualification)
        .expect("same original learning writer")
        .expect("complete original learning bytes");
    BTreeMap::from([
        (PathBuf::from("ledger"), ledger),
        (PathBuf::from("witness"), witness),
    ])
}
