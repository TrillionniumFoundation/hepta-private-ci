//! Rolling observations arrive one at a time. The real optional peer supplies
//! observations, MEM and temporal checks, and a read-only credit port.
//! The optional panel only releases evaluation outcomes after a prediction.
//! Training always stops at the 32nd actual consumption.
use super::*;
use crate::PlasticityTrustRegionV1;
use crate::TemporalCreditArmV1;
use crate::TemporalSplitV1;
use crate::cell_forecast_socket_tests::CreditPeer;
use pretty_assertions::assert_eq;

#[path = "cell_outside_readout_tests.rs"]
mod readout;
const COUNT: usize = 32;
const CAPACITY: usize = 256;
const ADDRESS: &str = "HEPTA_TEST_OUTSIDE_SERIES";

fn open_bound(fixture: &Fixture, library: Digest32) -> Journal {
    let mut spec = mem_spec();
    spec.definition.library_digest = library;
    let witness = checked(FileAnchorWitnessStore::open(
        fixture.file("witness"),
        JournalScope {
            scope_digest: d("series"),
            objective_digest: d("forecast"),
        },
        checked(Generation::new(/*value*/ 1)),
        CAPACITY,
    ));
    checked(Journal::open_temporal_memory(
        fixture.file("series"),
        witness,
        binding::bound_spec(),
        spec,
        CAPACITY,
    ))
}

fn read_next(port: &mut Port, j: usize) -> i32 {
    if let Some(channel) = &mut port.peer {
        checked(channel.write_all(b"N"));
        let mut v = [0; 4];
        checked(channel.read_exact(&mut v));
        i32::from_le_bytes(v)
    } else {
        [8 << 24, 0, -(8 << 24), 3, 3, 1 << 23, -1, 0][j % 8]
    }
}

fn store(owner: &mut Journal, port: &mut Port, value: i32, label: &str) -> CellMemStepInputV1 {
    let snapshot = checked(owner.mem_snapshot(&mem_spec().scope));
    let input = CellMemStepInputV1 {
        operation_id: id(label),
        macro_sequence: snapshot.checkpoint.macro_sequence() + 1,
        snapshot,
        action: CellMemActionV1::Write(value),
    };
    let CellMemStepEntryV1::Ready(prepared) = checked(owner.prepare_mem(input.clone())) else {
        panic!("duplicate write");
    };
    let token = checked(owner.admit_mem(*prepared));
    let result = checked(run_cell_mem(token, port));
    let committed = checked(owner.commit_mem(result));
    assert_eq!(values(&committed)[1], Some(value));
    input
}

fn replay(mut port: Port, index: u16) -> Digest32 {
    let fixture = Fixture::new();
    let mut journal = open_bound(&fixture, port.library_digest());
    let mut model = RecordedModel {
        readout: FixtureReadout::Current,
        ..Default::default()
    };
    let mut prior = binding::initialize(&mut journal, &mut model);
    let mut queries = Vec::new();
    let mut commits = Vec::new();
    let mut state = [4 * Q, 0];
    for j in 0..COUNT {
        let value = read_next(&mut port, j);
        let writer = store(
            &mut journal,
            &mut port,
            value,
            &format!("source-{index}-write-{j:02}"),
        );
        let obs = checked(pair(&journal, &prior, &writer));
        let time = 20 + 10 * j as u64;
        let mut query = request(
            &format!("source-{index}-prediction-{j:02}"),
            time,
            /*observation*/ 0,
        );
        let latest = CellTemporalMemSlotV1::Latest;
        query.observation = checked(journal.temporal_mem_observation(&obs, latest));
        let inference = checked(journal.infer_temporal_mem_with_clock(
            &obs,
            latest,
            query.clone(),
            &mut model,
            || time,
        ));
        let proposal = checked(decide_cell(inference, time + 1));
        prior = checked(commit_cell_step(&mut journal, proposal, time + 2));
        assert_eq!(prior.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(prior.representation.prediction_q24[0], i64::from(value));
        assert_eq!(model.features[j + 1], vec![i64::from(value), state[0]]);
        state = [
            port.step(state[0], i64::from(value)),
            port.step(state[1], state[0]),
        ];
        let trace = checked(
            checked(journal.snapshot(&trace_spec().scope))
                .checkpoint
                .ok_or("trace"),
        );
        assert_eq!(trace.trace_q24(), &state);
        queries.push(query);
        commits.push(checked(journal.head.ok_or("missing commit")));
    }
    assert_eq!((port.calls, port.steps), (4 * COUNT + 1, 2 * COUNT));
    assert!(
        commits
            .windows(2)
            .all(|pair| pair[1].sequence - pair[0].sequence == 5)
    );
    let plan = CellTemporalForecastPlanV1 {
        first: commits[0],
        cutoff: commits[COUNT - 1],
        split: TemporalSplitV1::Training,
        maximum_feedback_frames: 5,
        decay_per_frame_q24: Q,
        trust_region: PlasticityTrustRegionV1 {
            learning_rate_q24: Q / 2,
            maximum_group_delta_q24: Q,
            maximum_global_l1_q24: 2 * Q,
        },
    };
    let batch: Vec<_> = queries.iter().collect();
    let arm = TemporalCreditArmV1::Routed;
    let expected = checked(journal.preview_temporal_forecast(&batch, plan, arm));
    assert_eq!(expected.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        (
            expected.matched_feedback_count,
            expected.unobserved_action_count,
            expected.expired_feedback_count
        ),
        (31, 1, 0)
    );
    let fit = checked(journal.fit_temporal_readout(&batch, plan));
    assert_eq!(fit.credit(), &expected);
    let (before_loss, after_loss) = fit.training_loss_q48();
    assert!(before_loss >= after_loss);
    assert_eq!(
        journal.fit_temporal_readout(
            &batch,
            CellTemporalForecastPlanV1 {
                maximum_feedback_frames: 4,
                ..plan
            }
        ),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(
        journal.fit_temporal_readout(
            &batch,
            CellTemporalForecastPlanV1 {
                split: TemporalSplitV1::FrozenEvaluation,
                ..plan
            }
        ),
        Err(CellExecutionError::InvalidInput)
    );
    let before = journal.head;
    drop(journal);
    let mut journal = open_bound(&fixture, port.library_digest());
    assert_eq!(journal.head, before);
    let restored = checked(journal.preview_temporal_forecast(&batch, plan, arm));
    assert_eq!(restored, expected);
    assert_eq!(checked(journal.fit_temporal_readout(&batch, plan)), fit);
    if let Some(channel) = &mut port.peer
        && std::env::var_os(readout::PANEL).is_some()
    {
        readout::play(
            &mut journal,
            channel,
            readout::Panel {
                batch: &batch,
                plan,
                reference: &fit,
                features: checked(
                    model
                        .features
                        .last()
                        .map(Vec::as_slice)
                        .ok_or("observed inputs"),
                ),
                index,
            },
        );
        assert_eq!(port.local.calls, 0);
    } else if let Some(channel) = &mut port.peer {
        let mut credit = checked(CreditPeer::from_channel(checked(channel.try_clone()), b'C'));
        let agreed =
            checked(journal.preview_temporal_forecast_native(&batch, plan, arm, &mut credit));
        assert_eq!(agreed, expected);
        drop(credit);
        checked(channel.write_all(b"R"));
        for group in &agreed.group_deltas {
            checked(channel.write_all(&group.delta_q24.to_le_bytes()));
        }
        checked(channel.write_all(agreed.causal_training_digest.as_array()));
        let mut ack = [0];
        checked(channel.read_exact(&mut ack));
        assert_eq!(ack, *b"Y");
        assert_eq!(port.local.calls, 0);
    } else {
        assert_eq!(port.local.calls, port.calls);
    }
    assert_eq!(journal.head, before);
    assert_eq!((model.calls, model.reads), (COUNT + 1, 0));
    restored.causal_training_digest
}

#[test]
fn rolling_series_preserves_signed_history_and_rechecks_after_reopen() {
    let endpoint = std::env::var_os(ADDRESS);
    let (first, count) = readout::cases(endpoint.is_some());
    let mut digests = std::collections::BTreeSet::new();
    for index in 0..count {
        let peer = endpoint.as_ref().map(|address| {
            let mut stream = checked(UnixStream::connect(address));
            let limit = Some(Duration::from_secs(20));
            checked(stream.set_read_timeout(limit));
            checked(stream.set_write_timeout(limit));
            checked(stream.write_all(&[index as u8]));
            stream
        });
        let port = Port {
            peer,
            local: LiteralPort::default(),
            calls: 0,
            steps: 0,
        };
        assert!(digests.insert(replay(port, first + index)));
    }
}
