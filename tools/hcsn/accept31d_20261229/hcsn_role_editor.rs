//! Sealed HCSN proposal adapter for the isolated two-clock fixture.
//! A host must authenticate its role policy and the admitted calibration packet.
//! This module returns detached bytes and never installs or publishes a candidate.
use crate::cell_kernel::sealed::Kernel;
use crate::{
    CellDefinitionV1, CellExecutionError as Error, CellFamilyV1, CellOwnerJournalV1,
    CellOwnerSnapshotV1, CellRoleKernelV1, CellStateOwnerV1, CellUpdateCandidateV1,
    CellUpdateOutcomeV1, CellUpdatePortV1, CellUpdateRequestV1, FileAnchorWitnessStore,
    HcsnEventConfigV1, propose_cell_update,
};
use codex_hepta_types::{AuthorityPosture, CellRoleV1, CellUpdateModeV1, Digest32, StableId};
use std::io::Write;
use std::process::{Command, Stdio};
use std::time::Instant;

#[path = "hcsn_weights.rs"]
mod parameters;
#[path = "hcsn_spoken.rs"]
mod speech;

const WORKER: &str = include_str!("hcsn_bound_editor.py");
const PARAMETER: &str = "hcsn.clock0.row240.w2";
const BANK_SIZE: usize = 514 * 5 * 4;
const PACKET: usize = 56;
const SCALE: u64 = 1 << 30;
const CAP: u64 = 512 * 1024 * 1024;

pub type Bound = CellRoleKernelV1<HcsnEventConfigV1>;
pub type Definition = CellDefinitionV1<Bound>;
pub type Owner = CellOwnerJournalV1<FileAnchorWitnessStore, Bound>;

/// Expected policy from the host. The host, not this value, establishes identity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HostPolicy {
    pub family: CellFamilyV1,
    pub role: CellRoleV1,
    pub mode: CellUpdateModeV1,
    pub principal: Digest32,
    pub module: StableId,
    pub role_definition: Digest32,
}

#[derive(Default, Debug, Eq, PartialEq)]
pub struct Calls {
    pub learner: u32,
    pub parent_load: u32,
    pub external_start: u32,
    pub candidate_return: u32,
}

#[derive(Debug)]
pub struct Detached {
    pub candidate: CellUpdateCandidateV1,
    pub bytes: Vec<u8>,
}

/// No public constructor or clone. A ticket is consumed by one call, including on error.
/// The host is responsible for durable duplicate-proposal suppression across new tickets.
#[derive(Debug)]
pub struct Ticket {
    policy: HostPolicy,
    state: CellOwnerSnapshotV1<Bound>,
    request: CellUpdateRequestV1,
}

fn bank() -> Vec<u8> {
    parameters::TABLE
        .iter()
        .flatten()
        .flat_map(|w| w.to_be_bytes())
        .collect()
}

fn valid_request(req: &CellUpdateRequestV1) -> Result<(), Error> {
    let (parameter, credit, len, min_bytes): (&str, &[u8], usize, usize) = if speech::selected(req)
    {
        (
            speech::NAME,
            speech::CREDIT,
            speech::SUPPORT,
            speech::BYTES + speech::SUPPORT,
        )
    } else {
        (
            PARAMETER,
            b"fixture-gridpoint-target-q24-v1",
            PACKET,
            BANK_SIZE,
        )
    };
    let mut bytes = b"hepta.cell.trainable-mask.v1".to_vec();
    bytes.extend_from_slice(&(parameter.len() as u32).to_be_bytes());
    bytes.extend_from_slice(parameter.as_bytes());
    if req.trainable_parameters.len() != 1
        || req.trainable_parameters[0].as_str() != parameter
        || req.trainable_mask_digest != Digest32::of_bytes(&bytes)
        || req.credit_profile_digest != Digest32::of_bytes(credit)
        || req.dataset_digest.is_zero()
        || req.dataset_bytes != len as u64
        || req.dataset_bytes > req.budget.maximum_dataset_bytes
        || req.budget.maximum_steps != 1
        || !(1..=10_000_000).contains(&req.budget.maximum_elapsed_micros)
        || !(min_bytes as u64..=CAP).contains(&req.budget.maximum_working_bytes)
        || req.from_generation.get().checked_add(1) != Some(req.candidate_generation.get())
    {
        return Err(Error::InvalidInput);
    }
    Ok(())
}

fn verify_owner(
    def: &Definition,
    owner: &Owner,
    policy: &HostPolicy,
    req: &CellUpdateRequestV1,
) -> Result<CellOwnerSnapshotV1<Bound>, Error> {
    let seal = def.native.role_seal().ok_or(Error::InvalidDefinition)?;
    let role = &seal.role;
    let cap = &role.capability_profile;
    seal.check_scope(&req.scope)?;
    match cap.update_mode {
        CellUpdateModeV1::InferenceOnly => return Err(Error::InvalidInput),
        CellUpdateModeV1::OutcomeProposal
        | CellUpdateModeV1::OnlineConstrained
        | CellUpdateModeV1::BatchCandidate => {}
    }
    if policy.mode != cap.update_mode
        || role.role != policy.role
        || cap.role != role.role
        || def.native.family() != policy.family
        || policy.module != role.owner_module
        || cap.owner_module != policy.module
        || role.owner_module == role.evidence_owner
        || policy.principal != req.scope.principal_digest
        || policy.principal.is_zero()
        || policy.role_definition != seal.bound
        || def.semantic_digest()? != seal.bound
        || cap.authority.grants_any()
        || role.authority.grants_any()
    {
        return Err(Error::InvalidDefinition);
    }
    valid_request(req)?;
    if role.generation != def.runtime.generation
        || req.from_generation != role.generation
        || role.parameter_bundle_digest != def.bundle_digest
        || req.base_bundle_digest != def.bundle_digest
        || if speech::selected(req) {
            !speech::matches_definition(def, req)
        } else {
            def.runtime.weights_digest != def.bundle_digest
                || Digest32::of_bytes(&bank()) != def.bundle_digest
        }
    {
        return Err(Error::IncompatibleBundle);
    }
    let observed = owner.snapshot(&req.scope)?;
    if observed.definition_digest != seal.bound
        || observed.scope != req.scope
        || req.scope.cell_id != def.cell_id
        || observed.writer_epoch == 0
        || observed.source_frontier.is_zero()
        || observed.source_frontier != req.source_frontier
        || observed.checkpoint.is_none()
        || owner.pending_inference(&req.scope)?.is_some()
    {
        return Err(Error::StaleSource);
    }
    Ok(observed)
}

impl Ticket {
    pub fn bind(
        def: &Definition,
        owner: &Owner,
        policy: HostPolicy,
        req: &CellUpdateRequestV1,
    ) -> Result<Self, Error> {
        let state = verify_owner(def, owner, &policy, req)?;
        Ok(Self {
            policy,
            state,
            request: req.clone(),
        })
    }

    fn check(
        &self,
        def: &Definition,
        owner: &Owner,
        req: &CellUpdateRequestV1,
    ) -> Result<(), Error> {
        if req != &self.request {
            return Err(Error::InvalidInput);
        }
        if verify_owner(def, owner, &self.policy, req)? != self.state {
            return Err(Error::StaleSource);
        }
        Ok(())
    }

    fn packet(&self, data: &[u8; PACKET]) -> Result<u32, Error> {
        if speech::selected(&self.request) {
            if &data[..32] != self.request.dataset_digest.as_array()
                || &data[32..] != b"hcsn.speech.row0.6to5.v1"
            {
                return Err(Error::InvalidInput);
            }
            return Ok(1);
        }
        if Digest32::of_bytes(data) != self.request.dataset_digest {
            return Err(Error::InvalidInput);
        }
        let read_i64 = |i: usize| -> Result<i64, Error> {
            Ok(i64::from_be_bytes(
                data[i..i + 8].try_into().map_err(|_| Error::InvalidInput)?,
            ))
        };
        let checkpoint = self.state.checkpoint.as_ref().ok_or(Error::StaleSource)?;
        let current = checkpoint.signals_q24().next().ok_or(Error::StaleSource)?;
        if read_i64(32)? != 7 << 24 || read_i64(40)? != current {
            return Err(Error::InvalidInput);
        }
        let delta = read_i64(48)?
            .checked_sub(current)
            .ok_or(Error::InvalidInput)?;
        // Recompute the first committed coordinate from the supplied predecessor.
        // Only these four exact grid points are part of the calibration protocol.
        let mut expected = [0_u32; 8];
        for (slot, row) in [240_usize, 16, 497, 273].into_iter().enumerate() {
            let w = parameters::TABLE[row].map(u64::from);
            let j = 8 * slot;
            let b = u64::from(u32::from_be_bytes(
                data[j..j + 4].try_into().map_err(|_| Error::InvalidInput)?,
            ));
            let u = u64::from(u32::from_be_bytes(
                data[j + 4..j + 8]
                    .try_into()
                    .map_err(|_| Error::InvalidInput)?,
            ));
            if b > SCALE || u > SCALE {
                return Err(Error::InvalidInput);
            }
            expected[2 * slot] = ((w[0] * b + w[1] * u + w[2] * SCALE + SCALE / 2) / SCALE) as u32;
            expected[2 * slot + 1] = ((w[3] * u + w[4] * SCALE + SCALE / 2) / SCALE) as u32;
        }
        if checkpoint.state_q30().first() != Some(&expected) {
            return Err(Error::StaleSource);
        }
        match delta {
            0 => Ok(0),
            3072 if current > 0 && expected[0] <= (1 << 30) - (1 << 17) => Ok(1 << 17),
            _ => Err(Error::InvalidInput),
        }
    }

    fn tag(&self) -> Digest32 {
        let req = &self.request;
        let mut data = b"hepta.hcsn.bound-proposal.v1".to_vec();
        for digest in [
            self.policy.role_definition,
            req.scope.digest(),
            req.source_frontier,
            req.base_bundle_digest,
            req.trainable_mask_digest,
            req.dataset_digest,
            req.credit_profile_digest,
        ] {
            data.extend_from_slice(digest.as_array());
        }
        for n in [
            self.state.revision,
            self.state.writer_epoch,
            req.from_generation.get(),
            req.candidate_generation.get(),
            req.dataset_bytes,
            req.budget.maximum_dataset_bytes,
            req.budget.maximum_steps,
            req.budget.maximum_working_bytes,
            req.budget.maximum_elapsed_micros,
        ] {
            data.extend_from_slice(&n.to_be_bytes());
        }
        data.extend_from_slice(req.proposal_id.as_str().as_bytes());
        Digest32::of_bytes(&data)
    }
}

// The worker and its raw port are private. Only a checked Ticket can construct the port.
struct Worker<'a, F> {
    ticket: &'a Ticket,
    load: Option<F>,
    counts: &'a mut Calls,
    data: &'a [u8; PACKET],
    output: Option<Vec<u8>>,
    expected_speech: Option<Vec<u8>>,
}

fn hwm() -> Result<u64, Error> {
    let s = std::fs::read_to_string("/proc/self/status").map_err(|_| Error::OwnerUnavailable)?;
    s.lines()
        .find_map(|l| l.strip_prefix("VmHWM:"))
        .and_then(|s| s.split_whitespace().next())
        .and_then(|s| s.parse::<u64>().ok())
        .and_then(|n| n.checked_mul(1024))
        .ok_or(Error::OwnerUnavailable)
}

#[cfg(test)]
fn unpack(frame: &[u8], reply: &[u8]) -> Result<(Vec<u8>, u64), Error> {
    decode_reply(frame, reply, BANK_SIZE)
}
fn decode_reply(frame: &[u8], reply: &[u8], expected_size: usize) -> Result<(Vec<u8>, u64), Error> {
    if reply.len() != 72 + expected_size || &reply[..32] != Digest32::of_bytes(frame).as_array() {
        return Err(Error::InvalidInput);
    }
    let artifact = &reply[72..];
    if &reply[32..64] != Digest32::of_bytes(artifact).as_array() {
        return Err(Error::InvalidInput);
    }
    let child_rss = u64::from_be_bytes(reply[64..72].try_into().map_err(|_| Error::InvalidInput)?);
    if child_rss == 0 {
        return Err(Error::InvalidInput);
    }
    Ok((artifact.to_vec(), child_rss))
}

fn validate_bytes(child: &[u8]) -> Result<(), Error> {
    // The entire canonical table is compared. No second word may be edited.
    let mut target = bank();
    let offset = 4 * (240 * 5 + 2);
    let row = parameters::TABLE[240];
    let changed = row[2].checked_add(1 << 17).ok_or(Error::InvalidInput)?;
    if u64::from(row[0]) + u64::from(row[1]) + u64::from(changed) > SCALE - 3 {
        return Err(Error::InvalidInput);
    }
    target[offset..offset + 4].copy_from_slice(&changed.to_be_bytes());
    if child != target.as_slice() {
        return Err(Error::InvalidInput);
    }
    Ok(())
}

fn validated(
    req: &CellUpdateRequestV1,
    proposed: &CellUpdateCandidateV1,
    bytes: &[u8],
) -> Result<(), Error> {
    valid_request(req)?;
    if proposed.proposal_id != req.proposal_id
        || proposed.base_bundle_digest != req.base_bundle_digest
        || proposed.dataset_digest != req.dataset_digest
        || proposed.credit_profile_digest != req.credit_profile_digest
        || proposed.trainable_mask_digest != req.trainable_mask_digest
        || proposed.changed_parameters != req.trainable_parameters
        || proposed.candidate_generation != req.candidate_generation
        || proposed.candidate_artifact_digest != Digest32::of_bytes(bytes)
        || proposed.candidate_artifact_digest == req.base_bundle_digest
        || proposed.authority.grants_any()
        || proposed.executed_steps != 1
        || !(1..=req.budget.maximum_elapsed_micros).contains(&proposed.elapsed_micros)
        || !(1..=req.budget.maximum_working_bytes).contains(&proposed.peak_working_bytes)
    {
        return Err(Error::InvalidInput);
    }
    if speech::selected(req) {
        if bytes.len() != speech::BYTES {
            return Err(Error::InvalidInput);
        }
        Ok(())
    } else {
        validate_bytes(bytes)
    }
}

impl<F: FnOnce() -> Result<Vec<u8>, Error>> CellUpdatePortV1 for Worker<'_, F> {
    fn propose(&mut self, req: &CellUpdateRequestV1) -> Result<CellUpdateOutcomeV1, Error> {
        self.counts.learner += 1;
        let started = Instant::now();
        if req != &self.ticket.request {
            return Err(Error::InvalidInput);
        }
        if self.ticket.packet(self.data)? == 0 {
            return Ok(CellUpdateOutcomeV1::NoUpdate);
        }
        let read = self.load.take().ok_or(Error::InvalidInput)?;
        self.counts.parent_load += 1;
        let source = read()?;
        let (script, len) = if speech::selected(req) {
            self.expected_speech = Some(speech::expected(req, &source)?);
            (speech::PY, speech::BYTES)
        } else {
            if source.len() != BANK_SIZE
                || source != bank()
                || Digest32::of_bytes(&source) != req.base_bundle_digest
            {
                return Err(Error::IncompatibleBundle);
            }
            (WORKER, BANK_SIZE)
        };
        let mut frame = self.ticket.tag().as_array().to_vec();
        frame.extend_from_slice(self.data);
        frame.extend_from_slice(&source);
        let mut child = Command::new("/usr/bin/python3")
            .args(["-I", "-B", "-S", "-c", script])
            .env_clear()
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|_| Error::OwnerUnavailable)?;
        self.counts.external_start += 1;
        let sent = child
            .stdin
            .take()
            .ok_or(Error::OwnerUnavailable)
            .and_then(|mut input| input.write_all(&frame).map_err(|_| Error::OwnerUnavailable));
        let reply = child
            .wait_with_output()
            .map_err(|_| Error::OwnerUnavailable)?;
        sent?;
        if !reply.status.success() || !reply.stderr.is_empty() {
            return Err(Error::InvalidInput);
        }
        let (bytes, rss) = decode_reply(&frame, &reply.stdout, len)?;
        if speech::selected(req) {
            if self.expected_speech.as_ref() != Some(&bytes) {
                return Err(Error::InvalidInput);
            }
        } else {
            validate_bytes(&bytes)?;
        }
        let peak = rss.checked_add(hwm()?).ok_or(Error::CapacityExceeded)?;
        let elapsed =
            u64::try_from(started.elapsed().as_micros()).map_err(|_| Error::DeadlineExceeded)?;
        let candidate = CellUpdateCandidateV1 {
            proposal_id: req.proposal_id.clone(),
            base_bundle_digest: req.base_bundle_digest,
            dataset_digest: req.dataset_digest,
            credit_profile_digest: req.credit_profile_digest,
            trainable_mask_digest: req.trainable_mask_digest,
            candidate_generation: req.candidate_generation,
            candidate_artifact_digest: Digest32::of_bytes(&bytes),
            changed_parameters: req.trainable_parameters.clone(),
            executed_steps: 1,
            elapsed_micros: elapsed,
            peak_working_bytes: peak,
            authority: AuthorityPosture::DENY_ALL,
        };
        validated(req, &candidate, &bytes)?;
        self.output = Some(bytes);
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(candidate)))
    }
}

/// Return detached bytes only after both the legacy checks and the stricter
/// output checks succeed. No parent file read is necessary to reject bad tickets.
pub fn propose_bound(
    definition: &Definition,
    owner: &Owner,
    ticket: Ticket,
    request: &CellUpdateRequestV1,
    data: &[u8; PACKET],
    load: impl FnOnce() -> Result<Vec<u8>, Error>,
    calls: &mut Calls,
) -> Result<Option<Detached>, Error> {
    *calls = Calls::default();
    ticket.check(definition, owner, request)?;
    let change = ticket.packet(data)?;
    let mut worker = Worker {
        ticket: &ticket,
        load: Some(load),
        counts: calls,
        data,
        output: None,
        expected_speech: None,
    };
    let result = propose_cell_update(definition, owner, &mut worker, request)?;
    ticket.check(definition, owner, request)?;
    match (result, worker.output.take()) {
        (CellUpdateOutcomeV1::NoUpdate, None) if change == 0 => Ok(None),
        (CellUpdateOutcomeV1::Candidate(candidate), Some(bytes)) if change != 0 => {
            if speech::selected(request) && worker.expected_speech.as_ref() != Some(&bytes) {
                return Err(Error::InvalidInput);
            }
            validated(request, &candidate, &bytes)?;
            calls.candidate_return += 1;
            Ok(Some(Detached {
                candidate: *candidate,
                bytes,
            }))
        }
        _ => Err(Error::InvalidInput),
    }
}

#[cfg(test)]
mod checks {
    use super::*;

    #[test]
    fn receipt_and_payload_fail_closed_after_substitution() {
        let frame = b"fixed-identity";
        let mut child = bank();
        let offset = 4 * (240 * 5 + 2);
        let value = parameters::TABLE[240][2] + (1 << 17);
        child[offset..offset + 4].copy_from_slice(&value.to_be_bytes());
        let mut reply = Digest32::of_bytes(frame).as_array().to_vec();
        reply.extend_from_slice(Digest32::of_bytes(&child).as_array());
        reply.extend_from_slice(&1234_u64.to_be_bytes());
        reply.extend_from_slice(&child);
        assert!(unpack(frame, &reply).is_ok());
        assert!(validate_bytes(&child).is_ok());
        assert!(unpack(b"other", &reply).is_err());
        assert!(unpack(frame, &reply[1..]).is_err());
        for index in [0, 32, 72] {
            let mut bad = reply.clone();
            bad[index] ^= 1;
            assert!(unpack(frame, &bad).is_err());
        }
        let mut zero = reply.clone();
        zero[64..72].fill(0);
        assert!(unpack(frame, &zero).is_err());
        // A self-consistent output digest does not authorize a second edited word.
        child[0] ^= 1;
        reply[32..64].copy_from_slice(Digest32::of_bytes(&child).as_array());
        reply[72..].copy_from_slice(&child);
        assert!(unpack(frame, &reply).is_ok());
        assert!(validate_bytes(&child).is_err());
        assert!(validate_bytes(&bank()).is_err());
    }
}

#[cfg(test)]
pub(crate) fn check_mutations(req: &CellUpdateRequestV1, c: &CellUpdateCandidateV1, bytes: &[u8]) {
    assert!(validated(req, c, bytes).is_ok());
    for i in 0..10 {
        let mut x = c.clone();
        match i {
            0 => x.candidate_artifact_digest = Digest32::ZERO,
            1 => x.changed_parameters.clear(),
            2 => x.trainable_mask_digest = Digest32::ZERO,
            3 => x.peak_working_bytes = req.budget.maximum_working_bytes + 1,
            4 => x.elapsed_micros = req.budget.maximum_elapsed_micros + 1,
            5 => x.executed_steps = 0,
            6 => x.candidate_generation = req.from_generation,
            7 => x.base_bundle_digest = Digest32::ZERO,
            8 => x.dataset_digest = Digest32::ZERO,
            _ => x.credit_profile_digest = Digest32::ZERO,
        }
        assert!(validated(req, &x, bytes).is_err());
    }
    let mut bad = bytes.to_vec();
    bad[0] ^= 1;
    let mut x = c.clone();
    x.candidate_artifact_digest = Digest32::of_bytes(&bad);
    assert!(validated(req, &x, &bad).is_err());
}
