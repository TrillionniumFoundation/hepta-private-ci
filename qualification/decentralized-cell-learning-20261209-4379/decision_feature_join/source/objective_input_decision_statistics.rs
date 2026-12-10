//! Exact, rebuildable Decision-imitation statistics from sealed joins only.
//!
//! No persistent consume event, solver, adoption, OPE or model authority. The
//! view describes historical checks, not a live cross-owner transaction. A
//! subsequent use must rebuild from the current owners and qualified profile.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::OwnerLearningDecisionProjectionV1;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdObjectiveDecisionFeaturesV1;
use super::ObjectiveDecisionFeatureErrorV1;

const Q24: i128 = 1_i128 << 24;
const MAX_FEATURE_Q24: i64 = 1_i64 << 27;
const TARGET_RULE: &[u8] = b"hepta.agentd.decision-imitation.target.unit-one-hot.q24.v1";

#[derive(Debug, thiserror::Error)]
pub enum ObjectiveDecisionStatisticsErrorV1 {
    #[error("Decision statistics binding: {0}")]
    Binding(&'static str),
    #[error("Decision statistics current ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("Decision statistics current joined source: {0}")]
    Source(#[from] ObjectiveDecisionFeatureErrorV1),
    #[error("Decision statistics checked integer arithmetic")]
    Arithmetic,
}

/// Frozen, complete owner projection; never a caller-authored training receipt.
/// Matrix axes are `[ascending feature mask..., Q24 bias]`; cross columns use
/// the Ledger's exact canonical roster. Every member has weight one. The
/// selected propensity is neither a target value nor an importance weight.
#[derive(Debug, Eq, PartialEq)]
pub struct ObjectiveDecisionStatisticsV1 {
    ledger_binding_digest: Digest32,
    projection_digest: Digest32,
    profile_digest: Digest32,
    member_set_digest: Digest32,
    source_bindings_digest: Digest32,
    mask: Vec<usize>,
    roster: Vec<StableId>,
    n: u32,
    gram_q48: Vec<Vec<i128>>,
    cross_q48: Vec<Vec<i128>>,
    digest: Digest32,
}

impl ObjectiveDecisionStatisticsV1 {
    /// Every current Decision must occur exactly once. The rows are evaluated
    /// in the projection's canonical order, independent of their arrival order.
    /// A zero-length coordinate mask is the explicitly bias-only statistic.
    pub async fn rebuild(
        store: &CognitiveStore,
        ledger: &LedgerWriter,
        projection: &OwnerLearningDecisionProjectionV1,
        expected_profile_digest: Digest32,
        mask: &[usize],
        roster: &[StableId],
        rows: &[&AgentdObjectiveDecisionFeaturesV1<'_>],
    ) -> Result<Self, ObjectiveDecisionStatisticsErrorV1> {
        use ObjectiveDecisionStatisticsErrorV1::Arithmetic;
        use ObjectiveDecisionStatisticsErrorV1::Binding;

        projection.revalidate(ledger)?;
        let decisions = projection.decisions();
        if !(1..=4096).contains(&decisions.len()) || rows.len() > 4096 {
            return Err(Binding("cohort bound"));
        }
        if expected_profile_digest.is_zero() {
            return Err(Binding("feature profile"));
        }
        if mask.len() > 31 || mask.windows(2).any(|pair| pair[0] >= pair[1]) {
            return Err(Binding("ascending unique feature mask"));
        }
        if !(1..=128).contains(&roster.len())
            || roster.iter().collect::<BTreeSet<_>>().len() != roster.len()
        {
            return Err(Binding("action roster"));
        }
        let anchor = projection.binding_digest();
        let mut by_event = BTreeMap::new();
        let mut members = BTreeSet::new();
        for &row in rows {
            if row.projection.binding_digest() != anchor {
                return Err(Binding("projection cut"));
            }
            if row.profile_digest() != expected_profile_digest {
                return Err(Binding("feature profile"));
            }
            if !members.insert(row.source_member_digest())
                || by_event
                    .insert(row.decision().decision_event_digest(), row)
                    .is_some()
            {
                return Err(Binding("duplicate source member"));
            }
        }
        if by_event.len() != decisions.len() {
            return Err(Binding("complete Decision coverage"));
        }
        let width = mask.len() + 1;
        let mut gram = vec![vec![0_i128; width]; width];
        let mut cross = vec![vec![0_i128; roster.len()]; width];
        let mut member_bytes = b"hepta.agentd.decision-statistics.members.v1\0".to_vec();
        let mut binding_bytes = b"hepta.agentd.decision-statistics.bindings.v1\0".to_vec();
        let mut n = 0_u32;
        for decision in decisions {
            let event = decision.decision_event_digest();
            let row = by_event
                .get(&event)
                .ok_or(Binding("complete Decision coverage"))?;
            if row.decision() != decision {
                return Err(Binding("exact owner Decision"));
            }
            let teacher = decision.teacher_decision();
            if teacher.candidate_ids.as_slice() != roster {
                return Err(Binding("action roster"));
            }
            let selected = roster
                .iter()
                .position(|id| id == &teacher.selected_candidate_id)
                .ok_or(Binding("selected action"))?;
            row.revalidate(store, ledger).await?;
            let features = row.features().feature_vector_q24();
            let mut z = Vec::with_capacity(width);
            for &coordinate in mask {
                let value = *features
                    .get(coordinate)
                    .ok_or(Binding("feature coordinate"))?;
                if !(-MAX_FEATURE_Q24..=MAX_FEATURE_Q24).contains(&value) {
                    return Err(Binding("feature range"));
                }
                z.push(i128::from(value));
            }
            z.push(Q24);
            // At most 2^12 terms of magnitude 2^54 (Gram) or 2^51
            // (one-hot cross). Compute one triangle and mirror exact bits.
            for (i, &left) in z.iter().enumerate() {
                for (j, &right) in z[..=i].iter().enumerate() {
                    let product = left.checked_mul(right).ok_or(Arithmetic)?;
                    let sum = gram[i][j].checked_add(product).ok_or(Arithmetic)?;
                    gram[i][j] = sum;
                    gram[j][i] = sum;
                }
                let product = left.checked_mul(Q24).ok_or(Arithmetic)?;
                cross[i][selected] = cross[i][selected].checked_add(product).ok_or(Arithmetic)?;
            }
            member_bytes.extend_from_slice(row.source_member_digest().as_array());
            binding_bytes.extend_from_slice(row.binding_digest().as_array());
            n = n.checked_add(1).ok_or(Arithmetic)?;
        }
        projection.revalidate(ledger)?;
        let mut result = Self {
            ledger_binding_digest: projection.ledger_binding_digest(),
            projection_digest: anchor,
            profile_digest: expected_profile_digest,
            member_set_digest: Digest32::of_bytes(&member_bytes),
            source_bindings_digest: Digest32::of_bytes(&binding_bytes),
            mask: mask.to_vec(),
            roster: roster.to_vec(),
            n,
            gram_q48: gram,
            cross_q48: cross,
            digest: Digest32::ZERO,
        };
        let mut bytes = b"hepta.agentd.decision-statistics.q48.v1\0".to_vec();
        for digest in [
            result.ledger_binding_digest,
            result.projection_digest,
            result.profile_digest,
            result.member_set_digest,
            result.source_bindings_digest,
            result.target_rule_digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&n.to_be_bytes());
        bytes.extend_from_slice(&(mask.len() as u64).to_be_bytes());
        for &index in mask {
            bytes.extend_from_slice(&(index as u64).to_be_bytes());
        }
        bytes.extend_from_slice(&(roster.len() as u64).to_be_bytes());
        for action in roster {
            bytes.extend_from_slice(&(action.as_str().len() as u64).to_be_bytes());
            bytes.extend_from_slice(action.as_str().as_bytes());
        }
        for matrix in [&result.gram_q48, &result.cross_q48] {
            for value in matrix.iter().flatten() {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
        result.digest = Digest32::of_bytes(&bytes);
        Ok(result)
    }

    pub fn ledger_binding_digest(&self) -> Digest32 {
        self.ledger_binding_digest
    }

    pub fn projection_digest(&self) -> Digest32 {
        self.projection_digest
    }

    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }

    pub fn member_set_digest(&self) -> Digest32 {
        self.member_set_digest
    }

    pub fn source_bindings_digest(&self) -> Digest32 {
        self.source_bindings_digest
    }

    pub fn target_rule_digest(&self) -> Digest32 {
        Digest32::of_bytes(TARGET_RULE)
    }

    pub fn mask(&self) -> &[usize] {
        &self.mask
    }

    pub fn roster(&self) -> &[StableId] {
        &self.roster
    }

    pub fn n(&self) -> u32 {
        self.n
    }

    pub fn gram_q48(&self) -> &[Vec<i128>] {
        &self.gram_q48
    }

    pub fn cross_q48(&self) -> &[Vec<i128>] {
        &self.cross_q48
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}
