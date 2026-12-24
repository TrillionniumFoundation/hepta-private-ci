//! Canonical new-version binding validation; no scalar/model execution.
use super::types::MAX_RECURSIVE_EVENTS_PER_PATH_V1;
use super::types::MAX_RECURSIVE_INTEGER_MASS_V1;
use super::types::MAX_RECURSIVE_PATH_PAIRS_V1;
use super::types::MAX_RECURSIVE_ROOTS_V1;
use super::types::MAX_RECURSIVE_TOTAL_EVENTS_V1;
use super::types::PreparedRecursiveMeasureV1;
use super::types::RecursiveContextBindingV1;
use super::types::RecursiveCostArmV1;
use super::types::RecursiveCostLedgerBindingV1;
use super::types::RecursiveCostStageV1;
use super::types::RecursiveCostTreatmentV1;
use super::types::RecursiveExecutionPolicyV1;
use super::types::RecursiveHiaKernelV1;
use super::types::RecursiveMeasureErrorV1;
use super::types::RecursiveMeasureSpecV1;
use super::types::RecursivePathMeasureKindV1;
use super::types::RecursiveRootWeightingV1;
use codex_hepta_ndu::SubjectClass;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(super) fn require_digest(
    value: Digest32,
    name: &'static str,
) -> Result<(), RecursiveMeasureErrorV1> {
    if value.is_zero() {
        Err(RecursiveMeasureErrorV1::InvalidBinding(name))
    } else {
        Ok(())
    }
}
pub(super) fn put_id(bytes: &mut Vec<u8>, id: &StableId) -> Result<(), RecursiveMeasureErrorV1> {
    let length = id.as_str().len();
    if length == 0 || length > 256 {
        return Err(RecursiveMeasureErrorV1::LimitExceeded("identifier"));
    }
    bytes.extend_from_slice(&(length as u16).to_be_bytes());
    bytes.extend_from_slice(id.as_str().as_bytes());
    Ok(())
}
pub(super) fn put_digest(bytes: &mut Vec<u8>, digest: Digest32) {
    bytes.extend_from_slice(digest.as_array());
}
fn subject_tag(value: SubjectClass) -> u8 {
    match value {
        SubjectClass::System => 0,
        SubjectClass::Domain => 1,
        SubjectClass::Agent => 2,
        SubjectClass::Episode => 3,
    }
}
fn context_bytes(value: &RecursiveContextBindingV1) -> Result<Vec<u8>, RecursiveMeasureErrorV1> {
    if value.lower >= value.upper {
        return Err(RecursiveMeasureErrorV1::InvalidBinding("bounds"));
    }
    let mut bytes = Vec::new();
    put_id(&mut bytes, &value.owner_id)?;
    bytes.push(subject_tag(value.subject_class));
    put_id(&mut bytes, &value.subject_id)?;
    bytes.extend_from_slice(&value.generation.get().to_be_bytes());
    bytes.extend_from_slice(&value.parent_revision.get().to_be_bytes());
    for digest in [
        value.registered_profile_digest,
        value.objective_digest,
        value.coefficient_digest,
        value.preference_profile_digest,
        value.units_digest,
        value.outcome_observer_digest,
        value.law_digest,
        value.coupling_profile_digest,
        value.baseline_artifact_digest,
        value.candidate_artifact_digest,
        value.hierarchy_composition_digest,
    ] {
        require_digest(digest, "context digest")?;
        put_digest(&mut bytes, digest);
    }
    put_id(&mut bytes, &value.source_unit)?;
    bytes.extend_from_slice(&value.lower.raw().to_be_bytes());
    bytes.extend_from_slice(&value.upper.raw().to_be_bytes());
    for (index, profile) in value.hierarchy.iter().enumerate() {
        if usize::from(subject_tag(profile.subject_class)) != index {
            return Err(RecursiveMeasureErrorV1::InvalidBinding("subject hierarchy"));
        }
        bytes.push(subject_tag(profile.subject_class));
        put_id(&mut bytes, &profile.subject_id)?;
        for digest in [
            profile.objective_digest,
            profile.profile_digest,
            profile.aggregation_policy_digest,
        ] {
            require_digest(digest, "hierarchy profile")?;
            put_digest(&mut bytes, digest);
        }
        if profile.subject_class == value.subject_class
            && (profile.subject_id != value.subject_id
                || profile.objective_digest != value.objective_digest
                || profile.profile_digest != value.registered_profile_digest)
        {
            return Err(RecursiveMeasureErrorV1::InvalidBinding(
                "active subject profile",
            ));
        }
    }
    match &value.hia_target {
        None => bytes.push(0),
        Some(target) => {
            bytes.push(1);
            put_id(&mut bytes, &target.owner_id)?;
            bytes.push(match target.kernel {
                RecursiveHiaKernelV1::FullPathQ32V1 => 0,
                RecursiveHiaKernelV1::SingleStepQ32V1 => 1,
            });
            for digest in [
                target.source_digest,
                target.artifact_digest,
                target.runtime_digest,
                target.qualification_digest,
            ] {
                require_digest(digest, "hia target")?;
                put_digest(&mut bytes, digest);
            }
        }
    }
    Ok(bytes)
}
fn cost_bytes(value: &RecursiveCostLedgerBindingV1) -> Result<Vec<u8>, RecursiveMeasureErrorV1> {
    require_digest(value.ledger_digest, "cost ledger")?;
    require_digest(value.decision_point_digest, "decision point")?;
    if value.accounts.is_empty() || value.accounts.len() > 32 {
        return Err(RecursiveMeasureErrorV1::LimitExceeded("cost accounts"));
    }
    let mut bytes = Vec::new();
    put_digest(&mut bytes, value.ledger_digest);
    put_digest(&mut bytes, value.decision_point_digest);
    match value.pricing_digest {
        Some(digest) => {
            require_digest(digest, "pricing")?;
            bytes.push(1);
            put_digest(&mut bytes, digest);
        }
        None => bytes.push(0),
    }
    bytes.extend_from_slice(&(value.accounts.len() as u32).to_be_bytes());
    let mut previous: Option<&StableId> = None;
    for account in &value.accounts {
        if previous.is_some_and(|id| id >= &account.accounting_id) {
            return Err(RecursiveMeasureErrorV1::InvalidBinding(
                "cost account order",
            ));
        }
        previous = Some(&account.accounting_id);
        if account.treatment == RecursiveCostTreatmentV1::SharedSunkAtDecision
            && account.arm != RecursiveCostArmV1::Shared
        {
            return Err(RecursiveMeasureErrorV1::InvalidBinding("sunk allocation"));
        }
        put_id(&mut bytes, &account.accounting_id)?;
        put_id(&mut bytes, &account.owner_id)?;
        put_id(&mut bytes, &account.utility_axis)?;
        put_id(&mut bytes, &account.physical_unit)?;
        bytes.push(match account.arm {
            RecursiveCostArmV1::Baseline => 0,
            RecursiveCostArmV1::Candidate => 1,
            RecursiveCostArmV1::Shared => 2,
        });
        bytes.push(match account.stage {
            RecursiveCostStageV1::Diagnosis => 0,
            RecursiveCostStageV1::ProposalSearch => 1,
            RecursiveCostStageV1::WeightCopy => 2,
            RecursiveCostStageV1::Training => 3,
            RecursiveCostStageV1::Validation => 4,
            RecursiveCostStageV1::Rollback => 5,
            RecursiveCostStageV1::Inference => 6,
            RecursiveCostStageV1::Dispatch => 7,
            RecursiveCostStageV1::Migration => 8,
            RecursiveCostStageV1::PayloadIo => 9,
        });
        bytes.push(match account.treatment {
            RecursiveCostTreatmentV1::IncludedInEvents => 0,
            RecursiveCostTreatmentV1::IncludedInTerminal => 1,
            RecursiveCostTreatmentV1::PendingExternalPrice => 2,
            RecursiveCostTreatmentV1::SharedSunkAtDecision => 3,
        });
    }
    Ok(bytes)
}

/// Structural new binding; never encodes or changes HWPSME02.
pub fn prepare_recursive_measure_v1(
    spec: RecursiveMeasureSpecV1,
) -> Result<PreparedRecursiveMeasureV1, RecursiveMeasureErrorV1> {
    if spec.roots.is_empty() || spec.roots.len() > MAX_RECURSIVE_ROOTS_V1 {
        return Err(RecursiveMeasureErrorV1::LimitExceeded("roots"));
    }
    if spec.common_path_mass == 0 || spec.common_path_mass > MAX_RECURSIVE_INTEGER_MASS_V1 {
        return Err(RecursiveMeasureErrorV1::LimitExceeded("common path mass"));
    }
    if spec.execution_policy == RecursiveExecutionPolicyV1::RequireHiaOwnerPortAgreement
        && spec.context.hia_target.is_none()
    {
        return Err(RecursiveMeasureErrorV1::UnknownHiaOwner);
    }
    let single_step_only = spec.execution_policy
        == RecursiveExecutionPolicyV1::RequireHiaOwnerPortAgreement
        && spec
            .context
            .hia_target
            .as_ref()
            .is_some_and(|target| target.kernel == RecursiveHiaKernelV1::SingleStepQ32V1);
    let mut bytes = b"HWPRME01".to_vec();
    bytes.extend_from_slice(&context_bytes(&spec.context)?);
    bytes.extend_from_slice(&cost_bytes(&spec.costs)?);
    bytes.push(match spec.path_measure_kind {
        RecursivePathMeasureKindV1::DeclaredFiniteMeasure => 0,
        RecursivePathMeasureKindV1::FrozenEmpiricalMeasure => 1,
    });
    bytes.push(match spec.root_weighting {
        RecursiveRootWeightingV1::Uniform => 0,
        RecursiveRootWeightingV1::PositiveIntegerMasses => 1,
    });
    bytes.push(match spec.execution_policy {
        RecursiveExecutionPolicyV1::ReferenceOnly => 0,
        RecursiveExecutionPolicyV1::RequireHiaOwnerPortAgreement => 1,
    });
    bytes.extend_from_slice(&spec.common_path_mass.to_be_bytes());
    bytes.extend_from_slice(&(spec.roots.len() as u32).to_be_bytes());
    let mut previous_root: Option<&StableId> = None;
    let mut total_root_mass = 0_u64;
    let mut path_pair_count = 0_usize;
    let mut total_event_count = 0_usize;
    for root in &spec.roots {
        if previous_root.is_some_and(|id| id >= &root.root_id) {
            return Err(RecursiveMeasureErrorV1::InvalidBinding("root order"));
        }
        previous_root = Some(&root.root_id);
        if root.mass == 0
            || (spec.root_weighting == RecursiveRootWeightingV1::Uniform && root.mass != 1)
        {
            return Err(RecursiveMeasureErrorV1::InvalidBinding("root mass"));
        }
        total_root_mass = total_root_mass
            .checked_add(root.mass)
            .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
        if total_root_mass > MAX_RECURSIVE_INTEGER_MASS_V1 {
            return Err(RecursiveMeasureErrorV1::LimitExceeded("total root mass"));
        }
        if root.path_pairs.is_empty() {
            return Err(RecursiveMeasureErrorV1::MissingPathPair);
        }
        path_pair_count = path_pair_count
            .checked_add(root.path_pairs.len())
            .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
        if path_pair_count > MAX_RECURSIVE_PATH_PAIRS_V1 {
            return Err(RecursiveMeasureErrorV1::LimitExceeded("path pairs"));
        }
        put_id(&mut bytes, &root.root_id)?;
        bytes.extend_from_slice(&root.mass.to_be_bytes());
        bytes.extend_from_slice(&(root.path_pairs.len() as u32).to_be_bytes());
        let mut previous_pair: Option<&StableId> = None;
        let mut path_mass = 0_u64;
        for pair in &root.path_pairs {
            if previous_pair.is_some_and(|id| id >= &pair.path_pair_id) {
                return Err(RecursiveMeasureErrorV1::InvalidBinding("path pair order"));
            }
            previous_pair = Some(&pair.path_pair_id);
            if pair.mass == 0 {
                return Err(RecursiveMeasureErrorV1::InvalidBinding("path mass"));
            }
            path_mass = path_mass
                .checked_add(pair.mass)
                .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
            if path_mass > spec.common_path_mass {
                return Err(RecursiveMeasureErrorV1::InvalidBinding("within-root mass"));
            }
            put_id(&mut bytes, &pair.path_pair_id)?;
            bytes.extend_from_slice(&pair.mass.to_be_bytes());
            for digest in [pair.baseline_input_digest, pair.candidate_input_digest] {
                require_digest(digest, "path input")?;
                put_digest(&mut bytes, digest);
            }
            for count in [pair.baseline_event_count, pair.candidate_event_count] {
                if single_step_only && count != 1 {
                    return Err(RecursiveMeasureErrorV1::LimitExceeded(
                        "single-step horizon",
                    ));
                }
                if count == 0 || usize::from(count) > MAX_RECURSIVE_EVENTS_PER_PATH_V1 {
                    return Err(RecursiveMeasureErrorV1::LimitExceeded("path events"));
                }
                total_event_count = total_event_count
                    .checked_add(usize::from(count))
                    .ok_or(RecursiveMeasureErrorV1::Arithmetic)?;
                if total_event_count > MAX_RECURSIVE_TOTAL_EVENTS_V1 {
                    return Err(RecursiveMeasureErrorV1::LimitExceeded("total events"));
                }
                bytes.extend_from_slice(&count.to_be_bytes());
            }
        }
        if path_mass != spec.common_path_mass {
            return Err(RecursiveMeasureErrorV1::InvalidBinding(
                "within-root denominator",
            ));
        }
    }
    Ok(PreparedRecursiveMeasureV1 {
        spec,
        binding_digest: Digest32::of_bytes(&bytes),
        total_root_mass,
        path_pair_count,
        total_event_count,
    })
}
