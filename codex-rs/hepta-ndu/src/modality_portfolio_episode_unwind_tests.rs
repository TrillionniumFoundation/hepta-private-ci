//! Caught provider panics retain the ledger and paid/attempted evidence.
//! The SAME episode account rejects every later admission while that ledger
//! remains alive. The fixtures execute ordinary authority and encoder paths.
use super::*;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use pretty_assertions::assert_eq;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

#[derive(Clone, Copy)]
enum PanicPoint {
    Availability,
    PartialRead,
}

struct PanickingReader {
    inner: Reader,
    point: PanicPoint,
}
impl NduProjectionArtifactPort for PanickingReader {
    fn verify_available(
        &self,
        artifact: &NduDurableProjectionArtifactV2,
    ) -> Result<Digest32, NduHardeningError> {
        let actual = self.inner.verify_available(artifact);
        if matches!(self.point, PanicPoint::Availability) {
            panic!("injected availability unwind after actual entry");
        }
        actual
    }
}
impl NduPreferenceReadPortV1 for PanickingReader {
    fn read_into(
        &self,
        _: &NduDurableProjectionArtifactV2,
        out: &mut [u8],
        _: &WorkControlV1,
    ) -> Result<NduPreferenceReadEndV1, NduPreferenceReadFailureV1> {
        self.inner.byte_calls.fetch_add(1, Ordering::SeqCst);
        out[..3].copy_from_slice(&self.inner.bytes[..3]);
        panic!("injected read unwind after three actual writes");
    }
}

fn preference_unwind(successor_stage: bool, point: PanicPoint) {
    let budget = account(EPISODE_CAP);
    let mut auth = Auth::new();
    let mut first = intent(&auth, payload());
    first.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    auth.publish(&first, NduProjectionKindV1::Preference);
    let mut ledger = plain_ledger(&budget, &first.payload);
    let input = if successor_stage {
        bind_episode(&mut auth, &mut ledger, &first);
        let mut next = intent(&auth, successor(&first.payload));
        next.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
        auth.publish(&next, NduProjectionKindV1::Preference);
        next
    } else {
        first
    };
    let map = mapping(&input.payload);
    let proposal = if successor_stage {
        must(ledger.selected_preference_update_binding(&auth.owner, &input))
    } else {
        must(ledger.external_preference_origin_binding(&auth.owner, &map, &input))
    };
    let signed = auth.sign(proposal);
    let reader = PanickingReader {
        inner: Reader::new(&input, Fault::None),
        point,
    };
    let mut work = NduPreferenceWorkV1::default();
    let before = ledger.snapshot();
    let assurance = ledger.preference_assurance();
    let before_work = budget.snapshot().spent_units;
    let result = catch_unwind(AssertUnwindSafe(|| {
        let admission = EpisodePreferenceUseV1 {
            intent: &input,
            signed: &signed,
            reader: &reader,
            work: &mut work,
        };
        if successor_stage {
            ledger.adopt_selected_preference_v1(&mut auth.owner, admission)
        } else {
            ledger.bind_external_preference_origin_v1(&mut auth.owner, map.clone(), admission)
        }
    }));
    assert!(result.is_err());
    assert_eq!(ledger.snapshot(), before);
    assert_eq!(ledger.preference_assurance(), assurance);
    assert_eq!(ledger.known_paid_cost(), Some(FixedQ32::from_raw(PREFIX)));
    assert!(ledger.rejected_receipt().is_none());
    assert_eq!(
        (
            work.charged_units(),
            work.owner_entries(),
            work.consumer_entries()
        ),
        (COPY_WORK, 1, 1)
    );
    assert!(work.claimed_token_witness_sha256().is_some());
    assert_eq!(work.availability_attempts(), 1);
    assert_eq!(work.read_returns(), 0);
    assert!(work.read_end().is_none());
    assert!(work.read_failure().is_none());
    match point {
        PanicPoint::Availability => {
            assert_eq!(reader.inner.calls(), (1, 0));
            assert_eq!(work.read_attempts(), 0);
            assert!(work.returned_prefix().is_empty());
            assert!(work.availability_receipt().is_none());
        }
        PanicPoint::PartialRead => {
            assert_eq!(reader.inner.calls(), (1, 1));
            assert_eq!(work.read_attempts(), 1);
            assert!(work.availability_receipt().is_some());
            let raw = work.returned_prefix();
            assert_eq!(raw.len(), reader.inner.bytes.len() + 1);
            assert_eq!(&raw[..3], &reader.inner.bytes[..3]);
            assert!(raw[3..].iter().all(|byte| *byte == 0));
        }
    }
    let saved = budget.snapshot();
    assert_eq!(saved.spent_units, before_work + COPY_WORK);
    let failure = if successor_stage {
        "unwound preference successor"
    } else {
        "unwound preference origin"
    };
    assert_eq!(
        saved.first_failure,
        Some(EpisodeWorkFailureV1::Consumer(failure))
    );
    // A fresh graph is refused while the original ledger is still retained.
    assert!(EpisodeRiccatiGraphV1::new(&budget).is_err());
    let untouched = Reader::new(&input, Fault::None);
    let mut fresh_work = NduPreferenceWorkV1::default();
    let admission = EpisodePreferenceUseV1 {
        intent: &input,
        signed: &signed,
        reader: &untouched,
        work: &mut fresh_work,
    };
    let retried = if successor_stage {
        ledger.adopt_selected_preference_v1(&mut auth.owner, admission)
    } else {
        ledger.bind_external_preference_origin_v1(&mut auth.owner, map, admission)
    };
    assert!(matches!(retried, Err(EpisodePortfolioErrorV1::Work(_))));
    assert_eq!((untouched.calls(), fresh_work.charged_units()), ((0, 0), 0));
    assert_eq!(budget.snapshot(), saved);
    drop(ledger);
    assert_eq!(budget.snapshot(), saved);
}

#[test]
fn origin_availability_panic_rejects_account_before_ledger_drop() {
    preference_unwind(false, PanicPoint::Availability);
}
#[test]
fn origin_partial_read_panic_retains_full_unvalidated_buffer() {
    preference_unwind(false, PanicPoint::PartialRead);
}
#[test]
fn successor_availability_panic_rejects_account_before_ledger_drop() {
    preference_unwind(true, PanicPoint::Availability);
}
#[test]
fn successor_partial_read_panic_retains_full_unvalidated_buffer() {
    preference_unwind(true, PanicPoint::PartialRead);
}

struct PanickingEncoder {
    inner: LinearFixtureDriver,
}
impl SharedEncoderDriver for PanickingEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let _actual = self.inner.encode(request)?;
        panic!("injected encoder unwind after the original 32 MACs");
    }
}

#[test]
fn encoder_panic_keeps_paid_pending_state_and_rejects_live_account() {
    let budget = account(EPISODE_CAP);
    let mut auth = Auth::new();
    let mut first = intent(&auth, payload());
    first.accounting.paid_cost = FixedQ32::from_raw(PREFIX);
    auth.publish(&first, NduProjectionKindV1::Preference);
    let f = Fixture::new();
    let (mut encoder, calls, macs) = driver();
    let inputs = f.inputs();
    let mut configuration = parameters();
    configuration.policy =
        ModalityPortfolioPolicyV1::Committed(vec![ModalityPortfolioModalityV1::Image]);
    let session = must(F32PortfolioSessionV1::encode_and_initialize(
        configuration,
        f.layout(),
        &mut encoder,
        f.input(&inputs, "unwind-init"),
    ));
    let initial = session.snapshot();
    let (model, graph) = small_graph(&first.payload, &successor(&first.payload));
    let mut planned = must(EpisodeRiccatiGraphV1::new(&budget));
    must(planned.solve(&model, &graph));
    let map = must(CountedPortfolioActionMapV1::new(ACTIONS.map(id)));
    let root = must(planned.node_table(0, initial, &map));
    let mut ledger = must(EpisodePortfolioLedgerV1::new(
        &budget,
        session,
        origin(root.table().context.clone(), map),
    ));
    bind_episode(&mut auth, &mut ledger, &first);
    choose_episode(&mut ledger, &budget, &model, &root, "unwind-image-plan", 3);
    let before = ledger.snapshot();
    let before_latents = (*ledger.latents()).clone();
    let paid = ledger.known_paid_cost();
    let before_work = budget.snapshot().spent_units;
    let mut panicking = must(SharedEncoderOwnerV1::new(
        Fixture::encoder(),
        generation(),
        PanickingEncoder {
            inner: encoder.into_driver(),
        },
    ));
    let result = catch_unwind(AssertUnwindSafe(|| {
        ledger.run_refinement(&mut panicking, f.input(&inputs, "unwind-image"))
    }));
    assert!(result.is_err());
    assert_eq!(
        (calls.load(Ordering::SeqCst), macs.load(Ordering::SeqCst)),
        (2, 64)
    );
    assert_eq!(ledger.snapshot(), before);
    assert_eq!(ledger.latents(), &before_latents);
    assert_eq!(ledger.known_paid_cost(), paid);
    assert_eq!(
        paid,
        Some(FixedQ32::from_raw(PREFIX + PLAN_FEE + SERVICE_FEE))
    );
    assert_eq!(ledger.phase(), RiccatiLedgerPhaseV1::Blocked);
    assert!(ledger.pending().unwrap().effect_attempted);
    assert!(!ledger.pending().unwrap().effect_returned);
    let saved = budget.snapshot();
    assert!(saved.spent_units > before_work);
    assert_eq!(
        saved.first_failure,
        Some(EpisodeWorkFailureV1::Consumer("unwound ledger refinement"))
    );
    // This already-solved sibling handle also cannot hand off new tables.
    assert!(
        planned
            .node_table(
                0,
                initial,
                &CountedPortfolioActionMapV1::new(ACTIONS.map(id),).unwrap()
            )
            .is_err()
    );
    assert!(EpisodeRiccatiGraphV1::new(&budget).is_err());
    assert!(matches!(
        ledger.run_refinement(&mut panicking, f.input(&inputs, "not-a-retry"),),
        Err(EpisodePortfolioErrorV1::Work(_))
    ));
    assert_eq!(
        (calls.load(Ordering::SeqCst), macs.load(Ordering::SeqCst)),
        (2, 64)
    );
    assert_eq!(budget.snapshot(), saved);
    drop(ledger);
    drop(planned);
    assert_eq!(budget.snapshot(), saved);
}
