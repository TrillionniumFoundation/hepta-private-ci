//! Restricted offline two-coordinate TemporalTrace V2 learner.
//! Caller authenticates the journal, the training designation and the current
//! selector pin. No authority, deployment, calibration or observer is provided.
use crate::{
    AnchorWitnessStore, CellCheckpointV1, CellDefinitionV1, CellExecutionError as Error,
    CellFamilyV1, CellHistoricalCheckpointQueryV1 as Query, CellJournalPartitionV1,
    CellOwnerJournalV1, CellRoleKernelV1, CellUpdateBudgetV1, CellUpdateCandidateV1,
    CellUpdateOutcomeV1, CellUpdatePortV1, CellUpdateRequestV1, FrozenTemporalCreditProposalV1,
    ParameterGroupMapV1, PlasticityTrustRegionV1, TemporalCreditArmV1 as Arm,
    TemporalCreditContractV1, TemporalEligibilityActionV1, TemporalFeedbackV1,
    TemporalSplitV1, TemporalTraceConfigV2, accumulate_frozen_temporal_credit_q24,
    propose_cell_update,
};
use codex_hepta_types::{
    AuthorityPosture, CellRoleV1, CellUpdateModeV1, Digest32, Generation, StableId,
};

const Q: i64 = 1 << 24;
const LIMIT: u64 = 86_400_000_000;
pub type Role = CellRoleKernelV1<TemporalTraceConfigV2>;
pub type Part = CellJournalPartitionV1<Role>;
type Owner<W> = CellOwnerJournalV1<W, Role>;

fn join(domain: &[u8], ids: &[Digest32]) -> Digest32 {
    let mut bytes = domain.to_vec();
    for d in ids {
        bytes.extend_from_slice(d.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn named(text: &str) -> Result<StableId, Error> {
    StableId::new(text).map_err(|_| Error::InvalidInput)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Weights {
    pub bias_q24: i64,
    pub tau_us: u64,
}

impl Weights {
    pub fn bytes(self) -> [u8;16] {
        let mut out = [0;16];
        out[..8].copy_from_slice(&self.bias_q24.to_le_bytes());
        out[8..].copy_from_slice(&self.tau_us.to_le_bytes());
        out
    }

    /// Decode the exact selected payload. No scalar comes from an expected value.
    pub fn read(raw:&[u8],identity:Digest32)->Result<Self,Error> {
        if raw.len()!=16 || Digest32::of_bytes(raw)!=identity {
            return Err(Error::IncompatibleBundle);
        }
        let w=Self {
            bias_q24:i64::from_le_bytes(raw[..8].try_into().map_err(|_|Error::InvalidInput)?),
            tau_us:u64::from_le_bytes(raw[8..].try_into().map_err(|_|Error::InvalidInput)?),
        };
        if !(-Q..=Q).contains(&w.bias_q24) || !(1..=LIMIT).contains(&w.tau_us) {
            return Err(Error::InvalidInput);
        }
        Ok(w)
    }

    pub fn id(self) -> Digest32 { Digest32::of_bytes(&self.bytes()) }

    pub fn head(self) -> Digest32 {
        join(b"q61-local-bias-and-tau/1", &[self.id()])
    }

    pub fn manifest(self) -> Digest32 {
        join(b"q61-local-manifest/1", &[self.head(), self.id()])
    }

    fn native(self, normalization_digest: Digest32, generation: Generation)
        -> Result<TemporalTraceConfigV2, Error>
    {
        if !(-Q..=Q).contains(&self.bias_q24) || !(1..=LIMIT).contains(&self.tau_us) {
            return Err(Error::InvalidDefinition);
        }
        Ok(TemporalTraceConfigV2 {
            model_digest:self.head(), normalization_digest, generation,
            width:2, time_constant_micros:self.tau_us,
        })
    }

    fn bind(self, p: &Part) -> Result<(), Error> {
        let d = &p.definition;
        let r = &d.runtime;
        let role = d.native.role();
        let cfg = self.native(r.normalization_digest, r.generation)?;
        if r.weights_digest != self.id() || r.head_digest != self.head()
            || r.model_manifest_digest != self.manifest() || r.native_config_digest != cfg.digest()?
            || r.state_width != 2 || role.scope_digest != p.scope.digest()
            || role.authority.grants_any() || role.capability_profile.authority.grants_any()
            || role.capability_profile.update_mode != CellUpdateModeV1::OutcomeProposal
            || !matches!((d.native.family(), role.role),
                (CellFamilyV1::Prediction,CellRoleV1::Predictor)
                | (CellFamilyV1::Memory,CellRoleV1::MemoryRead))
        {
            return Err(Error::IncompatibleBundle);
        }
        d.semantic_digest()?;
        Ok(())
    }
}

/// A is the locally committed prediction. B is the next local observation
/// and must still be the journal tip. Future or evaluation pairs are rejected.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Pair {
    pub commits: [Query;2],
    pub split: TemporalSplitV1,
}

fn key(row: usize) -> Result<StableId,Error> {
    named(if row == 0 {"prediction-bias-0"} else {"trace-tau-us"})
}

fn evidence<W: AnchorWitnessStore>(
    owner: &mut Owner<W>, p: &Part, old: Weights, pair: &Pair, arm: Arm,
) -> Result<FrozenTemporalCreditProposalV1,Error> {
    old.bind(p)?;
    let [a,b] = &pair.commits;
    if pair.split != TemporalSplitV1::Training || a.scope != p.scope || b.scope != p.scope
        || a.operation_id == b.operation_id || a.commit_frame_anchor.sequence >= b.commit_frame_anchor.sequence
    {
        return Err(Error::InvalidInput);
    }
    let tip = owner.witnessed_checkpoint(&p.scope, &b.operation_id, b.semantic_request_digest)?;
    if tip.shared_frame_anchor != b.commit_frame_anchor { return Err(Error::StaleSource); }
    let audit = owner.witnessed_history(&pair.commits)?;
    let [first,second] = audit.checkpoints.as_slice() else {return Err(Error::InvalidInput)};
    if audit.observed_current_head != tip.shared_frame_anchor
        || audit.journal_header_digest != tip.journal_header_digest
        || second.partition_snapshot != tip.partition_snapshot || second.receipt != tip.receipt
        || first.receipt.checkpoint_after != second.receipt.checkpoint_before
    {
        return Err(Error::CommitConflict);
    }
    for entry in [first,second] {
        let s = &entry.partition_snapshot;
        let r = &entry.receipt;
        if s.scope != p.scope || s.writer_epoch != p.writer_epoch
            || s.source_frontier != p.source_frontier
            || s.definition_digest != p.definition.semantic_digest()?
            || r.scope != p.scope || r.source_frontier != p.source_frontier
            || r.bundle_digest != p.definition.bundle_digest || r.authority.grants_any()
            || r.deadline_exceeded || r.representation.drive_q24.len() != 2
            || r.representation.prediction_q24.as_slice() != [old.bias_q24,0]
            || s.checkpoint.as_ref().map(CellCheckpointV1::digest) != Some(r.checkpoint_after)
        {
            return Err(Error::StaleSource);
        }
        r.representation.validate()?;
    }
    let ca=first.partition_snapshot.checkpoint.as_ref().ok_or(Error::CommitConflict)?;
    let cb=second.partition_snapshot.checkpoint.as_ref().ok_or(Error::CommitConflict)?;
    if ca.sequence().checked_add(1) != Some(cb.sequence())
        || ca.monotonic_micros() >= cb.monotonic_micros()
    {
        return Err(Error::OperationConflict);
    }
    // Prescribed sensitivity probe. One Q24 LSB maps to a unit eligibility.
    // The fractional part would be lost if the projected Q24 were persisted.
    let fine = ((ca.trace_q61()[0] % (1_i128<<37))/(1_i128<<13)) as i64;
    let residual = (second.receipt.representation.drive_q24[0] - old.bias_q24).clamp(-Q,Q);
    let source = join(b"q61-local-action/1",&[
        audit.journal_header_digest, first.commit_frame_anchor.checkpoint_digest,
        first.receipt.operation_digest, first.receipt.semantic_request_digest,
        first.receipt.model_output_digest, first.receipt.checkpoint_after,
    ]);
    let feedback = join(b"q61-local-feedback/1",&[
        source, second.commit_frame_anchor.checkpoint_digest,
        second.receipt.operation_digest, second.receipt.semantic_request_digest,
        second.receipt.model_output_digest, second.receipt.checkpoint_after,
    ]);
    let contract=TemporalCreditContractV1 {
        owner_scope_digest:p.scope.digest(), model_digest:old.manifest(),
        generation:p.definition.runtime.generation.get(), cutoff_sequence:cb.sequence(),
        maximum_feedback_lag:1, decay_q24:Q/2,
        trust_region:PlasticityTrustRegionV1 {
            learning_rate_q24:Q/2, maximum_group_delta_q24:Q/4, maximum_global_l1_q24:Q/2,
        },
    };
    let action=TemporalEligibilityActionV1 {
        action_id:a.operation_id.clone(), owner_scope_digest:contract.owner_scope_digest,
        model_digest:contract.model_digest, source_receipt_digest:source,
        action_checkpoint_digest:ca.digest(), generation:contract.generation,
        sequence:ca.sequence(), split:pair.split, eligibility_q24:vec![Q,fine],
    };
    let outcome=TemporalFeedbackV1 {
        action_id:a.operation_id.clone(), owner_scope_digest:contract.owner_scope_digest,
        model_digest:contract.model_digest, source_receipt_digest:source,
        action_checkpoint_digest:ca.digest(), feedback_receipt_digest:feedback,
        generation:contract.generation, available_sequence:cb.sequence(), split:pair.split,
        modulator_q24:vec![residual,-residual],
    };
    let groups = [
        ParameterGroupMapV1 {
            group_id:key(0)?, eligibility_projection_q24:vec![Q,0],
            modulator_projection_q24:vec![Q,0],
        },
        ParameterGroupMapV1 {
            group_id:key(1)?, eligibility_projection_q24:vec![0,Q],
            modulator_projection_q24:vec![0,Q],
        },
    ];
    let result=accumulate_frozen_temporal_credit_q24(&[action],&[outcome],&groups,contract,arm)
        .map_err(|_| Error::InvalidInput)?;
    if result.authority.grants_any() || result.matched_feedback_count != 1
        || result.unobserved_action_count != 0 || result.expired_feedback_count != 0
        || result.group_deltas.len() != 2 || result.group_deltas[0].group_id != key(0)?
        || result.group_deltas[1].group_id != key(1)?
    {
        return Err(Error::InvalidInput);
    }
    Ok(result)
}

/// Comparators can inspect credit. Only Routed enters the successor constructor.
pub fn compare<W: AnchorWitnessStore>(
    owner: &mut Owner<W>, p: &Part, old: Weights, pair: &Pair, arm: Arm,
) -> Result<FrozenTemporalCreditProposalV1, Error> {
    evidence(owner,p,old,pair,arm)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Draft {
    pub request: CellUpdateRequestV1,
    pub candidate: CellUpdateCandidateV1,
    pub previous: Weights,
    pub next: Weights,
    pub source: Pair,
    pub pin: Digest32,
}

struct LocalPort {
    old:Weights,
    credit:FrozenTemporalCreditProposalV1,
    artifact:Option<Weights>,
}

impl CellUpdatePortV1 for LocalPort {
    fn propose(&mut self,r:&CellUpdateRequestV1) -> Result<CellUpdateOutcomeV1, Error> {
        if r.credit_profile_digest != self.credit.causal_training_digest {
            return Err(Error::StaleSource);
        }
        let updates=&self.credit.group_deltas;
        let step=i128::from(self.old.tau_us)*i128::from(updates[1].delta_q24)/i128::from(Q);
        let next=Weights {
            bias_q24:(self.old.bias_q24+updates[0].delta_q24).clamp(-Q,Q),
            tau_us:(i128::from(self.old.tau_us)+step).clamp(1,i128::from(LIMIT)) as u64,
        };
        let mut changed=vec![];
        if self.old.bias_q24 != next.bias_q24 { changed.push(key(0)?); }
        if self.old.tau_us != next.tau_us { changed.push(key(1)?); }
        if changed.is_empty() { return Ok(CellUpdateOutcomeV1::NoUpdate); }
        self.artifact=Some(next);
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
            proposal_id:r.proposal_id.clone(), base_bundle_digest:r.base_bundle_digest,
            dataset_digest:r.dataset_digest, credit_profile_digest:r.credit_profile_digest,
            trainable_mask_digest:r.trainable_mask_digest,
            candidate_generation:r.candidate_generation, candidate_artifact_digest:next.id(),
            changed_parameters:changed, executed_steps:1,
            // Local arithmetic payload accounting only, no wall or allocator claims.
            elapsed_micros:0, peak_working_bytes:64, authority:AuthorityPosture::DENY_ALL,
        })))
    }
}

pub fn propose<W: AnchorWitnessStore>(
    owner:&mut Owner<W>, p:&Part, old:Weights, pair:&Pair,
) -> Result<Option<Draft>, Error> {
    let credit=evidence(owner,p,old,pair,Arm::Routed)?;
    let params=vec![key(0)?,key(1)?];
    let mut mask=b"hepta.cell.trainable-mask.v1".to_vec();
    for name in &params {
        mask.extend_from_slice(&(name.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(name.as_str().as_bytes());
    }
    let generation=p.definition.runtime.generation;
    let next=Generation::new(generation.get().checked_add(1).ok_or(Error::InvalidInput)?)
        .map_err(|_| Error::InvalidInput)?;
    let request=CellUpdateRequestV1 {
        proposal_id:pair.commits[1].operation_id.clone(), scope:p.scope.clone(),
        base_bundle_digest:p.definition.bundle_digest, source_frontier:p.source_frontier,
        // Declared transfer = three 32-byte digests, not the journal scan or learner heap.
        dataset_digest:join(b"q61-local-data/1",&[
            p.definition.semantic_digest()?,p.source_frontier,credit.causal_training_digest,
        ]),
        dataset_bytes:96, credit_profile_digest:credit.causal_training_digest,
        trainable_mask_digest:Digest32::of_bytes(&mask), trainable_parameters:params,
        from_generation:generation, candidate_generation:next,
        budget:CellUpdateBudgetV1 {
            maximum_dataset_bytes:96, maximum_steps:1,
            maximum_elapsed_micros:1000, maximum_working_bytes:1024,
        },
    };
    let mut port=LocalPort { old,credit,artifact:None };
    let outcome=propose_cell_update(&p.definition,owner,&mut port,&request)?;
    let again=evidence(owner,p,old,pair,Arm::Routed)?;
    if again!=port.credit { return Err(Error::CommitConflict); }
    let CellUpdateOutcomeV1::Candidate(candidate)=outcome else {return Ok(None)};
    let payload=port.artifact.ok_or(Error::InvalidInput)?;
    if payload.id()!=candidate.candidate_artifact_digest {return Err(Error::CommitConflict);}
    let pin=join(b"q61-cold-checkout/1",&[
        p.scope.digest(), p.definition.semantic_digest()?, old.id(), payload.id(),
        request.dataset_digest,request.credit_profile_digest,request.trainable_mask_digest,
        Digest32::of_bytes(&next.get().to_be_bytes()),
    ]);
    Ok(Some(Draft {request,candidate:*candidate,previous:old,next:payload,source:pair.clone(),pin}))
}

/// One candidate, one parent. A terminal withdrawal never reactivates this
/// candidate. The latest record must be pinned by the outer controller.
#[derive(Clone,Copy,Debug,Eq,PartialEq)]
pub enum Phase { Staged, Selected, Withdrawn }

#[derive(Clone,Copy,Debug,Eq,PartialEq)]
pub struct Selector { pin: Digest32, phase: Phase }

impl Selector {
    pub fn new(draft:&Draft)->Self {Self {pin:draft.pin,phase:Phase::Staged}}
    pub fn phase(&self)->Phase {self.phase}
    pub fn bytes(&self)->[u8;33] {
        let mut out=[0;33];
        out[..32].copy_from_slice(self.pin.as_array());
        out[32]=match self.phase {Phase::Staged=>0,Phase::Selected=>1,Phase::Withdrawn=>2};
        out
    }
    pub fn digest(&self)->Digest32 {Digest32::of_bytes(&self.bytes())}
    pub fn restore(data:&[u8],expected:Digest32,draft:&Draft)->Result<Self,Error> {
        if data.len()!=33 || Digest32::of_bytes(data)!=expected
            || &data[..32]!=draft.pin.as_array()
        { return Err(Error::StaleSource); }
        let phase=match data[32] {
            0=>Phase::Staged,1=>Phase::Selected,2=>Phase::Withdrawn,
            _=>return Err(Error::InvalidInput),
        };
        Ok(Self {pin:draft.pin,phase})
    }
    pub fn transition(&self,expected:Digest32,to:Phase)->Result<Self,Error> {
        if self.digest()!=expected { return Err(Error::StaleSource); }
        match (self.phase,to) {
            (Phase::Withdrawn,Phase::Selected) | (_,Phase::Staged) => Err(Error::OperationConflict),
            _=>Ok(Self {pin:self.pin,phase:to}),
        }
    }
}

/// Verify the exact source/latest decision and reconstruct the shadow child
/// from the selected 16-byte artifact. Never migrates a mutable checkpoint.
pub fn checkout<W: AnchorWitnessStore>(
    owner:&mut Owner<W>, p:&Part, draft:&Draft, selector:Selector,
    expected:Digest32, payload:&[u8],
) -> Result<Part,Error> {
    if selector.digest()!=expected || selector.pin!=draft.pin
        || selector.phase!=Phase::Selected || payload!=draft.next.bytes()
    {return Err(Error::StaleSource);}
    if propose(owner,p,draft.previous,&draft.source)?.as_ref()!=Some(draft) {
        return Err(Error::CommitConflict);
    }
    let source=&p.definition;
    let mut scope=p.scope.clone();
    let version=draft.request.candidate_generation;
    scope.run_id=named(&format!("q61-shadow-{}",version.get()))?;
    if scope==p.scope {return Err(Error::ScopeMismatch);}
    let mut runtime=source.runtime.clone();
    let w=Weights::read(payload,draft.candidate.candidate_artifact_digest)?;
    let native=w.native(runtime.normalization_digest,version)?;
    runtime.generation=version;
    runtime.calibration.generation=version;
    runtime.model_manifest_digest=w.manifest();
    runtime.weights_digest=w.id();
    runtime.head_digest=w.head();
    runtime.native_config_digest=native.digest()?;
    let bundle=join(b"q61-child-bundle/1",&[
        draft.pin,selector.digest(),runtime.native_config_digest,w.manifest(),scope.digest(),
    ]);
    let base=CellDefinitionV1 {
        cell_id:source.cell_id.clone(),bundle_digest:bundle,
        state_schema_digest:source.state_schema_digest,runtime,native,
        candidates:source.candidates.clone(),max_input_bytes:source.max_input_bytes,
        max_queue_age_micros:source.max_queue_age_micros,max_resident_bytes:source.max_resident_bytes,
    };
    let mut role=source.native.role().clone();
    role.generation=version;
    role.scope_digest=scope.digest();
    role.lineage_digest=draft.pin;
    role.parameter_bundle_digest=bundle;
    let definition=base.bind_role(source.native.family(),&scope,role,source.native.metric_profile().clone())?;
    let next=Part {
        scope,definition,source_frontier:p.source_frontier,
        writer_epoch:p.writer_epoch.checked_add(1).ok_or(Error::InvalidInput)?,
    };
    w.bind(&next)?;
    Ok(next)
}


/// An explicitly withdrawn route can identify only the original, unchanged
/// partition. It does not undo side effects or erase the child's journal.
pub fn rollback<W: AnchorWitnessStore>(
    owner:&mut Owner<W>, p:&Part, draft:&Draft, selector:Selector, expected:Digest32,
) -> Result<Part,Error> {
    if selector.digest()!=expected || selector.pin!=draft.pin || selector.phase!=Phase::Withdrawn {
        return Err(Error::StaleSource);
    }
    if propose(owner,p,draft.previous,&draft.source)?.as_ref()!=Some(draft) {
        return Err(Error::CommitConflict);
    }
    Ok(p.clone())
}
