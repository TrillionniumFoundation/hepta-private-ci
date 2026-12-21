//! Separate-process historical readback; no Fixture, learner or authority object.
use crate::*;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::fs::{self};
use std::path::Path;
use std::path::PathBuf;

fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn owners(m: &FrozenScalarCreditMaterialV1) -> TemporalCreditOwnerBindingV1 {
    TemporalCreditOwnerBindingV1 {
        training_owner_id: id("controlled.training.owner"),
        attempt_id: m.request().proposal_id.clone(),
        source_owner_id: id("controlled.rows.owner"),
        source_authorization_id: id("controlled.rows.permission"),
        update_owner_id: id("controlled.model.owner"),
        update_authorization_id: id("controlled.model.permission"),
        scope_digest: m.request().scope.digest(),
        budget: m.request().budget.clone(),
    }
}
fn file(path: &Path) -> std::fs::File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .unwrap()
}
#[test]
#[ignore = "requires original retained controlled journals from the live qualification process"]
fn retained_original_journals_cold_read_without_live_objects() {
    let root = PathBuf::from(
        std::env::var_os("HEPTA_TEMPORAL_COLD_ROOT").expect("retained original root"),
    );
    for (name, count, snapshot) in [
        ("candidate", 2, "completed"),
        ("no-update", 2, "completed"),
        ("credit-error", 2, "completed"),
        ("precheck-source", 1, "after-rejection"),
        ("precheck-model", 1, "after-rejection"),
        ("precheck-current", 1, "after-rejection"),
        ("admission-ack", 1, "admission-uncertain"),
        ("completion-ack", 2, "completion-uncertain"),
        ("cold-empty", 0, "empty"),
    ] {
        let directory = root.join(name);
        let m = FrozenScalarCreditMaterialV1::from_bytes(
            &fs::read(directory.join("frozen-material.json")).unwrap(),
        )
        .unwrap();
        let o = owners(&m);
        let before = fs::read(directory.join("training")).unwrap();
        let witness_before = fs::read(directory.join("training-witness")).unwrap();
        assert_eq!(
            before,
            fs::read(directory.join(snapshot).join("training")).unwrap()
        );
        assert_eq!(
            witness_before,
            fs::read(directory.join(snapshot).join("training-witness")).unwrap()
        );
        let witness = FileAnchorWitnessStore::open(
            file(&directory.join("training-witness")),
            JournalScope {
                scope_digest: TemporalCreditJournalV1::<FileAnchorWitnessStore>::binding_digest(&o)
                    .unwrap(),
                objective_digest: Digest32::of_bytes(
                    b"controlled.scalar-credit.durable.qualification",
                ),
            },
            Generation::new(1).unwrap(),
            2,
        )
        .unwrap();
        let mut cold =
            TemporalCreditJournalV1::open(file(&directory.join("training")), witness, o.clone())
                .unwrap();
        let status = cold.readback().unwrap();
        let original_calls = match &status {
            TemporalCreditStatusV1::Empty => {
                assert_eq!(count, 0);
                None
            }
            TemporalCreditStatusV1::AdmittedUnknown(a) => {
                assert_eq!(count, 1);
                assert_eq!(&a.material, &m);
                assert_eq!(
                    crate::training_wire::encode_admission(&o, a).unwrap(),
                    fs::read(directory.join(snapshot).join("admission.json")).unwrap()
                );
                None
            }
            TemporalCreditStatusV1::Completed {
                admission: a,
                completion: c,
            } => {
                assert_eq!(count, 2);
                assert_eq!(&a.material, &m);
                assert_eq!(
                    crate::training_wire::encode_admission(&o, a).unwrap(),
                    fs::read(directory.join(snapshot).join("admission.json")).unwrap()
                );
                assert_eq!(
                    c.to_bytes(&m).unwrap(),
                    fs::read(directory.join(snapshot).join("completion.json")).unwrap()
                );
                if let Some(payload) = &c.candidate_payload {
                    assert_eq!(
                        payload,
                        &fs::read(directory.join(snapshot).join("candidate.bin")).unwrap()
                    );
                }
                Some(c.attempt.credit_calls_attempted)
            }
        };
        drop(cold);
        assert_eq!(before, fs::read(directory.join("training")).unwrap());
        assert_eq!(
            witness_before,
            fs::read(directory.join("training-witness")).unwrap()
        );
        println!(
            "COLD_ORIGINAL_READ case={name} frames={count} original_calls={original_calls:?} new_credit_calls=0"
        );
    }
}
