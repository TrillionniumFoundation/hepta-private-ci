use super::*;
use pretty_assertions::assert_eq;

const JOURNAL_FILE: &str = "hcsn-native-journal";

fn definition_event() -> CellDefinitionV1<HcsnEventConfigV1> {
    let base = temporal_definition();
    let native = HcsnEventConfigV1 {
        model_digest: base.native.model_digest,
        normalization_digest: base.native.normalization_digest,
        generation: base.native.generation,
        width: base.native.width,
    };
    let mut runtime = base.runtime;
    runtime.native_config_digest = checked(native.digest());
    runtime.encoder_digest = d("hcsn-event-input");
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("temporal-v2-bundle"),
        state_schema_digest: d("temporal-v2-schema"),
        runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn open_typed<K: CellKernelV1>(
    fixture: &Fixture,
    definition: CellDefinitionV1<K>,
) -> Result<CellOwnerJournalV1<FileAnchorWitnessStore, K>, CellExecutionError> {
    CellOwnerJournalV1::open(
        fixture.file(JOURNAL_FILE),
        fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition,
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )
}

struct EventEncoder(Cell<usize>);

impl CellInputEncoderV1<HcsnEventConfigV1> for EventEncoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, HcsnEventConfigV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        if query.observation.len() != 1 || query.observation[0] > 8 {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: query.encoder_digest,
            feature_vector_q24: vec![
                i64::from(query.observation[0]) * Q,
                query
                    .checkpoint
                    .and_then(|state| state.signals_q24().next())
                    .unwrap_or(0),
            ],
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}

fn commit<K: CellKernelV1>(
    owner: &mut CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    definition: &CellDefinitionV1<K>,
    encoder: &impl CellInputEncoderV1<K>,
    model: &mut impl NeuronInferenceControlPort,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(definition, owner, encoder, input, now));
    let inferred = checked(infer_cell(prepared, owner, model, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    checked(commit_cell_step(owner, proposal, now + 3))
}

use codex_hepta_types::CellRoleV1;
const MAP: [(CellFamilyV1, CellRoleV1); 17] = [
    (CellFamilyV1::Perception, CellRoleV1::Representation),
    (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
    (CellFamilyV1::Prediction, CellRoleV1::Predictor),
    (CellFamilyV1::Control, CellRoleV1::Value),
    (CellFamilyV1::Control, CellRoleV1::Decision),
    (CellFamilyV1::Control, CellRoleV1::Planner),
    (CellFamilyV1::Control, CellRoleV1::Router),
    (CellFamilyV1::Action, CellRoleV1::ActionProposal),
    (CellFamilyV1::Verification, CellRoleV1::Evaluator),
    (CellFamilyV1::Learning, CellRoleV1::Plasticity),
    (CellFamilyV1::Perception, CellRoleV1::Communication),
    (CellFamilyV1::Memory, CellRoleV1::Communication),
    (CellFamilyV1::Prediction, CellRoleV1::Communication),
    (CellFamilyV1::Control, CellRoleV1::Communication),
    (CellFamilyV1::Action, CellRoleV1::Communication),
    (CellFamilyV1::Verification, CellRoleV1::Communication),
    (CellFamilyV1::Learning, CellRoleV1::Communication),
];

#[test]
fn all_seventeen_role_bindings_commit_cold_replay_and_continue() {
    for (family, role) in MAP {
        let fixture = Fixture::new();
        let base = definition_event();
        let (description, metrics) = super::super::roles::describe(&base, role);
        let definition = checked(base.bind_role(family, &scope("run1"), description, metrics));
        let encoder = EventEncoder(Cell::new(0));
        let adapter = CellRoleEncoderV1(&encoder);
        let mut model = RecordedModel::default();
        let mut owner = checked(open_typed(&fixture, definition.clone()));
        for (op, ts, x) in [("begin", 10, 0), ("increase", 23, 7), ("hold", 50, 3)] {
            commit(
                &mut owner,
                &definition,
                &adapter,
                &mut model,
                request(op, ts, x),
            );
        }
        let before = checked(owner.snapshot(&scope("run1")));
        let state = before
            .checkpoint
            .as_ref()
            .unwrap_or_else(|| panic!("HCSN history"));
        assert_eq!(state.state_q30().len(), 2);
        assert!(state.state_q30().iter().flatten().all(|&v| v <= 1 << 30));
        assert_ne!(state.state_q30()[0][0], state.state_q30()[0][2]);
        assert_ne!(state.state_q30()[0][0], state.state_q30()[0][4]);
        assert_eq!(state.monotonic_micros(), 50);
        assert_eq!(state.bounded_encoded_bytes(), 312);
        let signal = state
            .signals_q24()
            .next()
            .unwrap_or_else(|| panic!("first"));
        let bytes = checked(std::fs::read(fixture.0.join(JOURNAL_FILE)));
        drop(owner);
        let mut cold = checked(open_typed(&fixture, definition.clone()));
        assert_eq!(checked(cold.snapshot(&scope("run1"))), before);
        assert_eq!(bytes, checked(std::fs::read(fixture.0.join(JOURNAL_FILE))));
        assert_eq!((model.calls, model.reads, encoder.0.get()), (3, 0, 3));
        commit(
            &mut cold,
            &definition,
            &adapter,
            &mut model,
            request("resume", 102, 1),
        );
        assert_eq!(model.features[3][1], signal);
        let after = checked(cold.snapshot(&scope("run1")));
        drop(cold);
        let second = checked(open_typed(&fixture, definition));
        assert_eq!(checked(second.snapshot(&scope("run1"))), after);
        assert_eq!((model.calls, model.reads, encoder.0.get()), (4, 0, 4));
    }
}

#[test]
fn recorded_journal_cannot_downgrade_to_trace() {
    let fixture = Fixture::new();
    let base = definition_event();
    let encoder = EventEncoder(Cell::new(0));
    let mut model = RecordedModel::default();
    let mut journal = checked(open_typed(&fixture, base.clone()));
    commit(
        &mut journal,
        &base,
        &encoder,
        &mut model,
        request("initial", 11, 8),
    );
    let snapshot = checked(journal.snapshot(&scope("run1")));
    drop(journal);
    let bytes = checked(std::fs::read(fixture.0.join(JOURNAL_FILE)));
    let mut other = temporal_definition();
    other.runtime = base.runtime.clone();
    other.runtime.native_config_digest = checked(other.native.digest());
    other.bundle_digest = base.bundle_digest;
    other.state_schema_digest = base.state_schema_digest;
    assert!(matches!(
        open_typed(&fixture, other),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(bytes, checked(std::fs::read(fixture.0.join(JOURNAL_FILE))));
    let recovered = checked(open_typed(&fixture, base));
    assert_eq!(snapshot, checked(recovered.snapshot(&scope("run1"))));
}

#[test]
fn real_owner_and_repeated_reopen_match_31_events() {
    let a = Fixture::new();
    let b = Fixture::new();
    let base = definition_event();
    let mut left = checked(open_typed(&a, base.clone()));
    let mut l = RecordedModel::default();
    let mut r = RecordedModel::default();
    let enc = EventEncoder(Cell::new(0));
    for i in 1..=31_u64 {
        let mut right = checked(open_typed(&b, base.clone()));
        let event = request(&format!("event-{i}"), 7 + i * i * 20, ((i * 7) % 9) as u8);
        let first = commit(&mut left, &base, &enc, &mut l, event.clone());
        let second = commit(&mut right, &base, &enc, &mut r, event);
        assert_eq!(first, second);
        assert_eq!(
            checked(left.snapshot(&scope("run1"))),
            checked(right.snapshot(&scope("run1")))
        );
    }
    assert_eq!(l.features, r.features);
}
