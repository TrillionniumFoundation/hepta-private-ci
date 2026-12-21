use crate::source_fixture::Fixture;
use crate::source_fixture::NOW;
use crate::source_fixture::d;
use crate::source_fixture::id;
use crate::training_authority_fixture::ControlledQualificationAuthority;
use crate::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;

pub(super) struct Case {
    pub directory: PathBuf,
    pub fixture: Fixture,
    pub material: FrozenScalarCreditMaterialV1,
    pub owners: TemporalCreditOwnerBindingV1,
    pub clock: Arc<AtomicU64>,
}
pub(super) struct LostAck {
    inner: FileAnchorWitnessStore,
    at: u64,
    fired: bool,
}
impl AnchorWitnessStore for LostAck {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(expected, next)?;
        if next.sequence == self.at && !self.fired {
            self.fired = true;
            Err(WitnessStoreError::Indeterminate)
        } else {
            Ok(())
        }
    }
}
impl Case {
    pub fn new(name: &str, fixture: Fixture) -> Self {
        let root = std::env::var_os("HEPTA_TEMPORAL_FIXTURE_ROOT")
            .map(PathBuf::from)
            .unwrap_or_else(|| {
                std::env::temp_dir().join(format!("hepta-temporal-retained-{}", std::process::id()))
            });
        fs::create_dir_all(&root).unwrap();
        let directory = root.join(name);
        fs::create_dir(&directory).unwrap();
        let budget = CellUpdateBudgetV1 {
            maximum_dataset_bytes: 1_048_576,
            maximum_steps: 64,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: 1_048_576,
        };
        let mut loaded = fixture.load();
        let material = FrozenScalarCreditMaterialV1::from_current(
            fixture.owners(),
            &mut loaded,
            fixture.operation(),
            id(&format!("controlled.typed.{name}")),
            budget.clone(),
            NOW,
        )
        .unwrap();
        let owners = TemporalCreditOwnerBindingV1 {
            training_owner_id: id("controlled.training.owner"),
            attempt_id: material.request().proposal_id.clone(),
            source_owner_id: id("controlled.rows.owner"),
            source_authorization_id: id("controlled.rows.permission"),
            update_owner_id: id("controlled.model.owner"),
            update_authorization_id: id("controlled.model.permission"),
            scope_digest: fixture.scope.digest(),
            budget,
        };
        write_new(
            &directory.join("frozen-material.json"),
            &material.to_bytes().unwrap(),
        );
        copy_tree(&fixture.directory, &directory.join("source-artifacts"));
        Self {
            directory,
            fixture,
            material,
            owners,
            clock: Arc::new(AtomicU64::new(NOW)),
        }
    }
    pub fn policy_path(&self) -> PathBuf {
        self.directory.join("controlled-authority-policy.json")
    }
    pub fn authority(&self) -> ControlledQualificationAuthority {
        ControlledQualificationAuthority::unissued(
            self.policy_path(),
            self.clock.clone(),
            &self.owners,
            &self.material,
            &self.fixture,
        )
    }
    fn file(&self, name: &str, new: bool) -> File {
        let mut options = OpenOptions::new();
        options.read(true).write(true);
        if new {
            options.create_new(true);
        }
        options.open(self.directory.join(name)).unwrap()
    }
    fn witness(&self, new: bool) -> FileAnchorWitnessStore {
        FileAnchorWitnessStore::open(
            self.file("training-witness", new),
            JournalScope {
                scope_digest: TemporalCreditJournalV1::<FileAnchorWitnessStore>::binding_digest(
                    &self.owners,
                )
                .unwrap(),
                objective_digest: d("controlled.scalar-credit.durable.qualification"),
            },
            Generation::new(1).unwrap(),
            2,
        )
        .unwrap()
    }
    pub fn create(&self) -> TemporalCreditJournalV1<FileAnchorWitnessStore> {
        let file = self.file("training", true);
        let witness = self.witness(true);
        File::open(&self.directory).unwrap().sync_all().unwrap();
        TemporalCreditJournalV1::create(file, witness, self.owners.clone()).unwrap()
    }
    pub fn create_lost_ack(&self, at: u64) -> TemporalCreditJournalV1<LostAck> {
        let file = self.file("training", true);
        let witness = LostAck {
            inner: self.witness(true),
            at,
            fired: false,
        };
        File::open(&self.directory).unwrap().sync_all().unwrap();
        TemporalCreditJournalV1::create(file, witness, self.owners.clone()).unwrap()
    }
    pub fn cold(&self) -> TemporalCreditJournalV1<FileAnchorWitnessStore> {
        TemporalCreditJournalV1::open(
            self.file("training", false),
            self.witness(false),
            self.owners.clone(),
        )
        .unwrap()
    }
    pub fn cold_empty(&self) -> TemporalCreditJournalV1<FileAnchorWitnessStore> {
        let file = self.file("training", true);
        let witness = self.witness(true);
        File::open(&self.directory).unwrap().sync_all().unwrap();
        TemporalCreditJournalV1::open(file, witness, self.owners.clone()).unwrap()
    }
    /// Archive original bytes while the single controlled writer is paused.
    /// Frame extraction is only archival; the product cold opener validates.
    pub fn snapshot(&self, name: &str) {
        let destination = self.directory.join(name);
        fs::create_dir(&destination).unwrap();
        let journal = fs::read(self.directory.join("training")).unwrap();
        let witness = fs::read(self.directory.join("training-witness")).unwrap();
        write_new(&destination.join("training"), &journal);
        write_new(&destination.join("training-witness"), &witness);
        let mut offset = 40;
        let mut frames = Vec::new();
        while offset < journal.len() {
            let size = u32::from_be_bytes(journal[offset..offset + 4].try_into().unwrap()) as usize;
            frames.push(&journal[offset + 4..offset + 4 + size]);
            offset += 4 + size + 32;
        }
        assert_eq!(offset, journal.len());
        assert!(frames.len() <= 2);
        let mut original_calls = None;
        if let Some(bytes) = frames.first() {
            let admitted = crate::training_wire::decode_admission(&self.owners, bytes).unwrap();
            write_new(&destination.join("admission.json"), bytes);
            write_new(
                &destination.join("material.json"),
                &admitted.material.to_bytes().unwrap(),
            );
            if let Some(bytes) = frames.get(1) {
                let completed =
                    ScalarCreditCompletionV1::from_bytes(bytes, &admitted.material).unwrap();
                write_new(&destination.join("completion.json"), bytes);
                if let Some(payload) = &completed.candidate_payload {
                    write_new(&destination.join("candidate.bin"), payload);
                }
                original_calls = Some(completed.attempt.credit_calls_attempted);
            }
        }
        if self.policy_path().is_file() {
            write_new(
                &destination.join("controlled-authority-policy.json"),
                &fs::read(self.policy_path()).unwrap(),
            );
        }
        write_new(
            &destination.join("ARCHIVE.json"),
            &serde_json::to_vec_pretty(&serde_json::json!({
                "frames":frames.len(),"historical_credit_calls":original_calls,
                "journal_product_digest":Digest32::of_bytes(&journal).to_string(),
                "witness_product_digest":Digest32::of_bytes(&witness).to_string(),
                "recovery_issues_no_permission":true
            }))
            .unwrap(),
        );
        println!(
            "RETAINED {:?} frames={} original_calls={original_calls:?}",
            destination,
            frames.len()
        );
    }
    pub fn record_failure(&self, failure: &TemporalCreditRunFailureV1) {
        write_new(&self.directory.join("CURRENT_RUN_OBSERVATION.json"),&serde_json::to_vec_pretty(&serde_json::json!({
            "error":format!("{:?}",failure.error),
            "model_consumer_entries":failure.model_consumer_entries,
            "source_consumer_entries":failure.source_consumer_entries,
            "proposal_entries":failure.proposal_entries,
            "original_credit_calls":failure.observed_completion.as_ref().map(|c|c.attempt.credit_calls_attempted),
            "preproposal_rejection_this_run":failure.proposal_entries==0,
            "unknown_history_is_not_zero":true
        })).unwrap());
    }
}
fn write_new(path: &Path, bytes: &[u8]) {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .unwrap();
    file.write_all(bytes).unwrap();
    file.sync_all().unwrap();
    File::open(path.parent().unwrap())
        .unwrap()
        .sync_all()
        .unwrap();
}
fn copy_tree(source: &Path, target: &Path) {
    fs::create_dir(target).unwrap();
    for entry in fs::read_dir(source).unwrap() {
        let entry = entry.unwrap();
        let kind = entry.file_type().unwrap();
        if kind.is_dir() {
            copy_tree(&entry.path(), &target.join(entry.file_name()));
        } else {
            assert!(kind.is_file());
            write_new(
                &target.join(entry.file_name()),
                &fs::read(entry.path()).unwrap(),
            );
        }
    }
}
