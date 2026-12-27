//! Lossless shard coverage and exact two-level integer-mass aggregation.
use super::binding::put_digest;
use super::binding::put_id;
use super::scalar::RecursivePairReceiptV1;
use super::scalar::pair_digest;
use super::types::PreparedRecursiveMeasureV1;
use super::types::RecursiveCostTreatmentV1;
use super::types::RecursiveExecutionPolicyV1;
use super::types::RecursiveMeasureErrorV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveShardReceiptV1 {
    binding_digest: Digest32,
    entries: Vec<RecursivePairReceiptV1>,
    shard_digest: Digest32,
}
impl RecursiveShardReceiptV1 {
    pub fn entries(&self) -> &[RecursivePairReceiptV1] {
        &self.entries
    }
    pub const fn shard_digest(&self) -> Digest32 {
        self.shard_digest
    }
}

fn validate_pair_membership(
    prepared: &PreparedRecursiveMeasureV1,
    pair: &RecursivePairReceiptV1,
) -> Result<(), RecursiveMeasureErrorV1> {
    if pair.binding_digest != prepared.binding_digest || pair.receipt_digest != pair_digest(pair) {
        return Err(RecursiveMeasureErrorV1::BindingMismatch);
    }
    let root = prepared
        .spec
        .roots
        .get(pair.root_index)
        .ok_or(RecursiveMeasureErrorV1::UnknownRoot)?;
    let expected = root
        .path_pairs
        .get(pair.pair_index)
        .ok_or(RecursiveMeasureErrorV1::UnknownPathPair)?;
    if pair.mass != expected.mass
        || pair.baseline.input_digest != expected.baseline_input_digest
        || pair.candidate.input_digest != expected.candidate_input_digest
        || pair.baseline.values.len() != usize::from(expected.baseline_event_count) + 1
        || pair.candidate.values.len() != usize::from(expected.candidate_event_count) + 1
    {
        return Err(RecursiveMeasureErrorV1::BindingMismatch);
    }
    match (
        prepared.spec.execution_policy,
        pair.owner_context_receipt.is_some(),
        pair.hia_observations.is_some(),
    ) {
        (RecursiveExecutionPolicyV1::ReferenceOnly, false, false)
        | (RecursiveExecutionPolicyV1::RequireHiaOwnerPortAgreement, true, true) => Ok(()),
        _ => Err(RecursiveMeasureErrorV1::MissingHiaEvidence),
    }
}

/// A shard retains the original pair receipts. It contains no rounded mean.
/// Identical-valued but differently registered paths are not deduplicated.
pub fn make_recursive_shard_v1(
    prepared: &PreparedRecursiveMeasureV1,
    mut entries: Vec<RecursivePairReceiptV1>,
) -> Result<RecursiveShardReceiptV1, RecursiveMeasureErrorV1> {
    if entries.is_empty() || entries.len() > prepared.path_pair_count {
        return Err(RecursiveMeasureErrorV1::LimitExceeded("shard entries"));
    }
    entries.sort_by_key(|pair| (pair.root_index, pair.pair_index));
    let mut seen = BTreeSet::new();
    let mut bytes = b"hepta.wsp.recursive-shard.v1\0".to_vec();
    put_digest(&mut bytes, prepared.binding_digest);
    bytes.extend_from_slice(&(entries.len() as u64).to_be_bytes());
    for pair in &entries {
        validate_pair_membership(prepared, pair)?;
        if !seen.insert((pair.root_index, pair.pair_index)) {
            return Err(RecursiveMeasureErrorV1::DuplicatePathPair);
        }
        put_digest(&mut bytes, pair.receipt_digest);
    }
    Ok(RecursiveShardReceiptV1 {
        binding_digest: prepared.binding_digest,
        entries,
        shard_digest: Digest32::of_bytes(&bytes),
    })
}

/// numerator / denominator is measured in Q32 raw units. The represented real
/// utility is numerator / (denominator * 2^32). Denominators are positive.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ExactRecursiveQ32MeanV1 {
    numerator_raw: i128,
    denominator: u64,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RecursiveDirectedRawBandV1 {
    pub lower_raw: i128,
    pub upper_raw: i128,
}
impl ExactRecursiveQ32MeanV1 {
    pub const fn numerator_raw(&self) -> i128 {
        self.numerator_raw
    }
    pub const fn denominator(&self) -> u64 {
        self.denominator
    }

    /// Outward floor/ceil after all aggregation, including negative values.
    /// i128 is deliberate: a difference can exceed the signed-Q32 i64 range.
    pub fn directed_raw_band(&self) -> Result<RecursiveDirectedRawBandV1, RecursiveMeasureErrorV1> {
        let denominator = i128::from(self.denominator);
        if denominator <= 0 {
            return Err(RecursiveMeasureErrorV1::Arithmetic);
        }
        let lower_raw = self.numerator_raw.div_euclid(denominator);
        let upper_raw = lower_raw
            .checked_add(i128::from(self.numerator_raw.rem_euclid(denominator) != 0))
            .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
        Ok(RecursiveDirectedRawBandV1 {
            lower_raw,
            upper_raw,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveRootReceiptV1 {
    root_id: StableId,
    root_mass: u64,
    path_pair_count: usize,
    baseline: ExactRecursiveQ32MeanV1,
    candidate: ExactRecursiveQ32MeanV1,
    delta: ExactRecursiveQ32MeanV1,
}
impl RecursiveRootReceiptV1 {
    pub fn root_id(&self) -> &StableId {
        &self.root_id
    }
    pub const fn root_mass(&self) -> u64 {
        self.root_mass
    }
    pub const fn path_pair_count(&self) -> usize {
        self.path_pair_count
    }
    pub const fn baseline(&self) -> ExactRecursiveQ32MeanV1 {
        self.baseline
    }
    pub const fn candidate(&self) -> ExactRecursiveQ32MeanV1 {
        self.candidate
    }
    pub const fn delta(&self) -> ExactRecursiveQ32MeanV1 {
        self.delta
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveCohortReceiptV1 {
    binding_digest: Digest32,
    baseline: ExactRecursiveQ32MeanV1,
    candidate: ExactRecursiveQ32MeanV1,
    delta: ExactRecursiveQ32MeanV1,
    roots: Vec<RecursiveRootReceiptV1>,
    path_pair_count: usize,
    total_event_count: usize,
    hia_owner_port_pairs: usize,
    pending_external_accounts: usize,
    canonical_bytes: Vec<u8>,
    evidence_digest: Digest32,
}
impl RecursiveCohortReceiptV1 {
    pub const fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
    pub const fn baseline(&self) -> ExactRecursiveQ32MeanV1 {
        self.baseline
    }
    pub const fn candidate(&self) -> ExactRecursiveQ32MeanV1 {
        self.candidate
    }
    pub const fn delta(&self) -> ExactRecursiveQ32MeanV1 {
        self.delta
    }
    pub fn roots(&self) -> &[RecursiveRootReceiptV1] {
        &self.roots
    }
    pub const fn path_pair_count(&self) -> usize {
        self.path_pair_count
    }
    pub const fn total_event_count(&self) -> usize {
        self.total_event_count
    }
    pub const fn hia_owner_port_pairs(&self) -> usize {
        self.hia_owner_port_pairs
    }
    pub const fn pending_external_accounts(&self) -> usize {
        self.pending_external_accounts
    }
    pub fn canonical_bytes(&self) -> &[u8] {
        &self.canonical_bytes
    }
    pub const fn evidence_digest(&self) -> Digest32 {
        self.evidence_digest
    }
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    pub const fn global_ndu_comparison_evaluated(&self) -> bool {
        false
    }
    pub const fn population_bound_established(&self) -> bool {
        false
    }
    pub const fn external_net_costs_applied(&self) -> bool {
        false
    }
    /// Actual owner-port authenticity needs its external execution chain.
    pub const fn native_execution_authenticated_by_this_module(&self) -> bool {
        false
    }
}

fn add_product(sum: i128, mass: u64, value: i128) -> Result<i128, RecursiveMeasureErrorV1> {
    let product = i128::from(mass)
        .checked_mul(value)
        .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
    sum.checked_add(product)
        .ok_or(RecursiveMeasureErrorV1::Arithmetic)
}
fn exact_triplet(
    baseline: i128,
    candidate: i128,
    denominator: u64,
) -> Result<[ExactRecursiveQ32MeanV1; 3], RecursiveMeasureErrorV1> {
    if denominator == 0 {
        return Err(RecursiveMeasureErrorV1::Arithmetic);
    }
    let delta = candidate
        .checked_sub(baseline)
        .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
    Ok([
        ExactRecursiveQ32MeanV1 {
            numerator_raw: baseline,
            denominator,
        },
        ExactRecursiveQ32MeanV1 {
            numerator_raw: candidate,
            denominator,
        },
        ExactRecursiveQ32MeanV1 {
            numerator_raw: delta,
            denominator,
        },
    ])
}
fn put_exact(bytes: &mut Vec<u8>, value: ExactRecursiveQ32MeanV1) {
    bytes.extend_from_slice(&value.numerator_raw.to_be_bytes());
    bytes.extend_from_slice(&value.denominator.to_be_bytes());
}

/// Requires full coverage exactly once. Each root has the same declared
/// within-root mass D. Thus
///   U = sum_r m_r sum_j q_rj U_rj / (D * sum_r m_r).
/// A different per-root denominator rejects at preparation; no pooling or
/// hidden denominator conversion is attempted. Shard order has no effect.
pub fn merge_recursive_shards_v1(
    prepared: &PreparedRecursiveMeasureV1,
    shards: &[RecursiveShardReceiptV1],
) -> Result<RecursiveCohortReceiptV1, RecursiveMeasureErrorV1> {
    if shards.is_empty() || shards.len() > prepared.path_pair_count {
        return Err(RecursiveMeasureErrorV1::LimitExceeded("shards"));
    }
    let mut pairs = BTreeMap::new();
    for shard in shards {
        if shard.binding_digest != prepared.binding_digest {
            return Err(RecursiveMeasureErrorV1::BindingMismatch);
        }
        for pair in &shard.entries {
            validate_pair_membership(prepared, pair)?;
            if pairs
                .insert((pair.root_index, pair.pair_index), pair)
                .is_some()
            {
                return Err(RecursiveMeasureErrorV1::DuplicatePathPair);
            }
        }
    }
    if pairs.len() != prepared.path_pair_count {
        return Err(RecursiveMeasureErrorV1::MissingPathPair);
    }
    let mut roots = Vec::with_capacity(prepared.spec.roots.len());
    let mut baseline_sum = 0_i128;
    let mut candidate_sum = 0_i128;
    let mut hia_owner_port_pairs = 0_usize;
    for (root_index, root) in prepared.spec.roots.iter().enumerate() {
        let mut root_baseline = 0_i128;
        let mut root_candidate = 0_i128;
        let mut root_path_mass = 0_u64;
        for (pair_index, expected) in root.path_pairs.iter().enumerate() {
            let pair = pairs
                .get(&(root_index, pair_index))
                .ok_or(RecursiveMeasureErrorV1::MissingPathPair)?;
            root_path_mass = root_path_mass
                .checked_add(pair.mass)
                .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
            root_baseline = add_product(
                root_baseline,
                expected.mass,
                i128::from(pair.baseline.values[0].raw()),
            )?;
            root_candidate = add_product(
                root_candidate,
                expected.mass,
                i128::from(pair.candidate.values[0].raw()),
            )?;
            hia_owner_port_pairs += usize::from(pair.hia_observations.is_some());
        }
        if root_path_mass != prepared.spec.common_path_mass {
            return Err(RecursiveMeasureErrorV1::InvalidBinding("covered path mass"));
        }
        baseline_sum = add_product(baseline_sum, root.mass, root_baseline)?;
        candidate_sum = add_product(candidate_sum, root.mass, root_candidate)?;
        let [baseline, candidate, delta] = exact_triplet(
            root_baseline,
            root_candidate,
            prepared.spec.common_path_mass,
        )?;
        roots.push(RecursiveRootReceiptV1 {
            root_id: root.root_id.clone(),
            root_mass: root.mass,
            path_pair_count: root.path_pairs.len(),
            baseline,
            candidate,
            delta,
        });
    }
    let denominator = prepared
        .spec
        .common_path_mass
        .checked_mul(prepared.total_root_mass)
        .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
    let [baseline, candidate, delta] = exact_triplet(baseline_sum, candidate_sum, denominator)?;
    let pending_external_accounts = prepared
        .spec
        .costs
        .accounts
        .iter()
        .filter(|account| account.treatment == RecursiveCostTreatmentV1::PendingExternalPrice)
        .count();
    let mut bytes = b"HWPRRC01".to_vec();
    put_digest(&mut bytes, prepared.binding_digest);
    for count in [
        roots.len(),
        prepared.path_pair_count,
        prepared.total_event_count,
        hia_owner_port_pairs,
        pending_external_accounts,
    ] {
        bytes.extend_from_slice(&(count as u64).to_be_bytes());
    }
    bytes.extend_from_slice(&prepared.total_root_mass.to_be_bytes());
    bytes.extend_from_slice(&prepared.spec.common_path_mass.to_be_bytes());
    for value in [baseline, candidate, delta] {
        put_exact(&mut bytes, value);
    }
    for root in &roots {
        put_id(&mut bytes, &root.root_id)?;
        bytes.extend_from_slice(&root.root_mass.to_be_bytes());
        bytes.extend_from_slice(&(root.path_pair_count as u64).to_be_bytes());
        for value in [root.baseline, root.candidate, root.delta] {
            put_exact(&mut bytes, value);
        }
    }
    for pair in pairs.values() {
        put_digest(&mut bytes, pair.receipt_digest);
    }
    // deny-all, global comparison false, population bound false,
    // external cost subtraction false, native authenticity not established.
    bytes.extend_from_slice(&[0; 5]);
    Ok(RecursiveCohortReceiptV1 {
        binding_digest: prepared.binding_digest,
        baseline,
        candidate,
        delta,
        roots,
        path_pair_count: prepared.path_pair_count,
        total_event_count: prepared.total_event_count,
        hia_owner_port_pairs,
        pending_external_accounts,
        evidence_digest: Digest32::of_bytes(&bytes),
        canonical_bytes: bytes,
    })
}
