//! Signed shadow pair with fixed labels. The existing single-probe learning
//! and consumption paths keep the only deployment decision.
use std::fs::File;
use std::path::Path;

use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::inspect_ledger;

use super::super::Active;
use super::super::Case;
use super::super::sample::Replica;
use super::Captured;
use super::FixedQ32;
use super::consumption::persist;
use crate::AgentdForecastBankV1 as Bank;
use crate::AgentdSelectedForecastV1;
use crate::IntuitionPolicyLearningSink;
use crate::PreparedAgentdIntuitionDecisionV3;
use codex_hepta_bellman_operator::TerminalCellProfileV1 as Profile;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1 as Snapshot;
use codex_hepta_types::Digest32;

pub(super) struct Pending {
    active: Active,
    bank: Bank,
    receipt: Digest32,
    source: Replica,
}

pub(super) async fn prepare(
    case: Case,
    frozen: &Snapshot,
    profile: &Profile,
    fit: &AgentdSelectedForecastV1,
    first: (
        &PreparedAgentdIntuitionDecisionV3,
        &IntuitionPolicyLearningSink,
    ),
    root: &Path,
) -> Option<Box<Pending>> {
    let Case::Sample(data) = case else {
        return None;
    };
    let source = data.replica?;
    let id = crate::selected_forecast_replica_v1(frozen).unwrap();
    assert_ne!(id, crate::selected_forecast_probe_v1(frozen).unwrap());
    assert_ne!(id, frozen.request.source_run_id);
    let active = super::super::begin(case, Some(&id)).await.unwrap();
    let second = (&active.retained.prepared, active.sink.as_ref());
    assert!(Bank::open(frozen, profile, fit, first, first).is_err());
    assert!(Bank::open(frozen, profile, fit, second, first).is_err());
    let bank = Bank::open(frozen, profile, fit, first, second).unwrap();
    let receipt = persist(root, "bank-plan", bank.plan());
    if source == Replica::External {
        // Bind the two contexts and all three candidate probabilities before
        // the primary SAMPLE frame. Its flush also flushes this line.
        let ticket = data.ticket;
        use std::fmt::Write as _;
        let mut encoded = String::with_capacity(bank.plan().len() * 2);
        for byte in bank.plan() {
            write!(encoded, "{byte:02x}").unwrap();
        }
        println!("PLAN {ticket} {receipt} {id} {encoded}");
    }
    Some(Box::new(Pending {
        active,
        bank,
        receipt,
        source,
    }))
}

impl Pending {
    pub(super) async fn verify(
        self,
        case: Case,
        first: &Captured,
        primary_value: FixedQ32,
        parent: u64,
        primary_home: &Path,
        root: &Path,
    ) {
        let Self {
            active,
            bank,
            receipt,
            source,
        } = self;
        let Case::Sample(sample) = case else {
            panic!("missing paired sample");
        };
        let label = match source {
            Replica::Local(v) => v,
            Replica::External => sample.outcome(
                "B2",
                &active.status.run_id,
                receipt,
                u64::try_from(case.training_value().raw()).unwrap(),
                parent,
                false,
            ),
        };
        let other = super::observe(
            &active.fixture.state,
            &active.sink,
            active.retained,
            active.status,
            active.event,
            case,
            (label, None),
        )
        .await;
        let primary = (&first.handle, &first.capture);
        let secondary = (&other.handle, &other.capture);
        let mut packet = std::fs::read(root.join("bank-plan")).unwrap();
        assert_eq!(packet, bank.plan());
        let start = packet.len() - 24;
        packet[start..].rotate_left(8);
        assert!(
            bank.read_back(Digest32::of_bytes(&packet), primary, secondary)
                .await
                .is_err()
        );
        assert!(bank.read_back(receipt, primary, primary).await.is_err());
        assert!(bank.read_back(receipt, secondary, primary).await.is_err());
        let read = bank.read_back(receipt, primary, secondary).await.unwrap();
        assert!(bank.read_back(receipt, primary, secondary).await.unwrap() == read);
        assert!(!read.evidence.is_zero());
        let count = [case.training_value(), primary_value, label]
            .into_iter()
            .map(|x| u64::from(x == FixedQ32::ONE))
            .sum::<u64>();
        assert_eq!(read.estimate_q32, (2 * count + 1) << 29);
        assert_eq!(read.reference_q32, parent);
        let mut observed = receipt.as_array().to_vec();
        observed.extend_from_slice(read.evidence.as_array());
        observed.extend_from_slice(&read.estimate_q32.to_be_bytes());
        observed.extend_from_slice(&read.reference_q32.to_be_bytes());
        for (key, home, head) in [
            ("bank-first", primary_home, first.head),
            (
                "bank-replica",
                &active.fixture.state.identity().home_root,
                other.head,
            ),
        ] {
            let bytes = std::fs::read(home.join("committed-decision/ledger")).unwrap();
            persist(root, key, &bytes);
            observed.extend_from_slice(head.as_array());
        }
        persist(root, "bank-observation", &observed);
        if source == Replica::External {
            // Publish the diagnostic answer before the C label can be requested.
            let ticket = sample.ticket;
            let q = read.estimate_q32;
            let proof = read.evidence;
            println!("ESTIMATE {ticket} {receipt} {q} {proof}");
        }
        other.cancellation.cancel();
        other.actor.await.unwrap().unwrap();
        active.cancellation.cancel();
        active.server.await.unwrap().unwrap();
    }
}

pub(super) fn shadow(root: &Path) -> Digest32 {
    let plan = std::fs::read(root.join("bank-plan")).unwrap();
    let result = std::fs::read(root.join("bank-observation")).unwrap();
    assert_eq!(result.len(), 144);
    assert_eq!(&result[..32], Digest32::of_bytes(&plan).as_array());
    Digest32::of_parts(&[b"fixture.forecast-bank.shadow.v1", &plan, &result])
}

// Recompute the shadow answer from the two archived terminal histories. The
// signed C checkpoint includes the digest of their heads, plan and readout.
pub(super) fn recover(root: &Path, source: FixedQ32, prior: u64, checkpoint: &[u8]) {
    assert_eq!(checkpoint, shadow(root).as_array());
    let plan = std::fs::read(root.join("bank-plan")).unwrap();
    let result = std::fs::read(root.join("bank-observation")).unwrap();
    let layout = plan
        .strip_prefix(b"hepta.agentd.forecast-bank.jeffreys-brier.v1\0")
        .unwrap();
    assert_eq!(layout.len(), 88);
    assert_eq!(
        &layout[..32],
        std::fs::read(root.join("before-observation")).unwrap()
    );
    assert_ne!(&layout[..32], &layout[32..64]);
    let train = u64::from(source == FixedQ32::ONE);
    for (slot, k) in [1_u64, 0, 2].into_iter().enumerate() {
        assert_eq!(
            &layout[64 + 8 * slot..72 + 8 * slot],
            &((1 + 2 * (k + train)) << 29).to_be_bytes()
        );
    }
    let read = |name: &str, slot: usize| {
        let chain_digest = result[80 + 32 * slot..112 + 32 * slot]
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>()
            .parse()
            .unwrap();
        let history = inspect_ledger(
            File::open(root.join(name)).unwrap(),
            super::digest("binding:state-admission-lock"),
            64,
            LedgerAnchor {
                sequence: 2,
                chain_digest,
            },
        )
        .unwrap();
        let [d, o] = history.records() else {
            panic!("expected exactly one pair")
        };
        let LedgerEvent::AuthenticatedDecisionV2(action) = &d.event else {
            panic!("missing signed action")
        };
        let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &o.event else {
            panic!("missing signed outcome")
        };
        assert_eq!(action.selected_candidate_id, super::id("action.read"));
        assert_eq!(action.episode_id, outcome.episode_id);
        assert!(!outcome.authentication_digest.is_zero());
        let label = outcome.value.unwrap();
        assert!(label == FixedQ32::ONE || label == FixedQ32::ZERO);
        let evidence = Digest32::of_parts(&[
            b"hepta.agentd.selected-forecast.observed.v1",
            &layout[32 * slot..32 * slot + 32],
            o.event_digest.as_array(),
            history.head_digest.as_array(),
        ]);
        (
            action.episode_id.clone(),
            u64::from(label == FixedQ32::ONE),
            evidence,
        )
    };
    let (i, x, a) = read("bank-first", 0);
    let (j, y, b) = read("bank-replica", 1);
    assert_ne!(i, j);
    let q = (1 + 2 * (train + x + y)) << 29;
    assert_eq!(&result[64..72], &q.to_be_bytes());
    assert_eq!(&result[72..80], &prior.to_be_bytes());
    let digest = Digest32::of_parts(&[
        b"hepta.agentd.forecast-bank.observed.v1",
        &result[..32],
        a.as_array(),
        b.as_array(),
        &q.to_be_bytes(),
    ]);
    assert_eq!(&result[32..64], digest.as_array());
    println!("SHADOW {train} {x} {y} {q} {prior} {i} {j} {digest}");
}
