//! Contract A candidate: canonical Preference bytes, bounded reads and work.
//! These public values are proposals/evidence, never final-use authority.
//! HNDPREF1 is a NEW payload schema, not a claim about existing host artifacts.

use std::error::Error;
use std::fmt;

use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::NduDurableProjectionArtifactV2;
use crate::NduHardeningError;
use crate::NduOwnerError;
use crate::NduProjectionArtifactPort;
use crate::PreferenceState;
use crate::SubjectClass;

pub const NDU_PREFERENCE_PAYLOAD_MAX_BYTES_V1: usize = 65_536;
pub(crate) const COPY_WORK: u64 = 24 * 65_537 + 4 * 4_096;
const Q: i64 = 1_i64 << 32;

#[derive(Debug)]
pub enum NduPreferenceAdoptionErrorV1 {
    Binding(&'static str),
    Read(NduHardeningError),
    Authority(FinalUseError),
    Owner(NduOwnerError),
    Control(WorkControlError),
}
impl fmt::Display for NduPreferenceAdoptionErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for NduPreferenceAdoptionErrorV1 {}

/// Untrusted canonical payload proposal. The exact bytes are read again inside
/// the original final-use boundary before they can be adopted.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NduPreferencePayloadV1 {
    pub objective_digest: Digest32,
    pub subject_digest: Digest32,
    pub state: PreferenceState,
}
impl NduPreferencePayloadV1 {
    pub fn canonical_bytes(&self) -> Result<Vec<u8>, NduPreferenceAdoptionErrorV1> {
        let s = &self.state;
        if self.objective_digest.is_zero()
            || self.subject_digest.is_zero()
            || s.state_digest.is_zero()
            || (s.revision.get() == 1) != s.predecessor_digest.is_zero()
            || s.values.is_empty()
            || s.values.len() > 64
            || s.subject_id.as_str().len() > 256
            || s.values
                .iter()
                .any(|v| v.axis.as_str().len() > 256 || !(-Q..=Q).contains(&v.value.raw()))
            || s.values.windows(2).any(|w| w[0].axis >= w[1].axis)
        {
            return Err(NduPreferenceAdoptionErrorV1::Binding("payload domain"));
        }
        let state_bytes = crate::preference::canonical_preference_state_bytes(
            &s.subject_id,
            s.subject_class,
            s.revision,
            s.predecessor_digest,
            &s.values,
        );
        if Digest32::of_bytes(&state_bytes) != s.state_digest {
            return Err(NduPreferenceAdoptionErrorV1::Binding("state digest"));
        }
        let mut bytes = b"HNDPREF1".to_vec();
        bytes.extend_from_slice(self.objective_digest.as_array());
        bytes.extend_from_slice(self.subject_digest.as_array());
        bytes.extend_from_slice(&(s.values.len() as u16).to_be_bytes());
        bytes.extend_from_slice(&state_bytes);
        bytes.extend_from_slice(s.state_digest.as_array());
        if bytes.len() > NDU_PREFERENCE_PAYLOAD_MAX_BYTES_V1 {
            return Err(NduPreferenceAdoptionErrorV1::Binding("payload size"));
        }
        Ok(bytes)
    }
}

/// Explicit subject/registry/units and two-axis order, frozen at strict origin.
/// Its fields are not self-authenticating: the adoption grant binds all of them.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NduPreferenceMappingV1 {
    pub subject_id: StableId,
    pub subject_class: SubjectClass,
    pub subject_digest: Digest32,
    pub objective_digest: Digest32,
    pub registry_digest: Digest32,
    pub units_digest: Digest32,
    pub axes: [StableId; 2],
}
impl NduPreferenceMappingV1 {
    pub(crate) fn project(
        &self,
        p: &NduPreferencePayloadV1,
    ) -> Result<[FixedQ32; 2], NduPreferenceAdoptionErrorV1> {
        if p.state.values.is_empty()
            || p.state.values.len() > 64
            || self.subject_id.as_str().len() > 256
            || self.subject_id != p.state.subject_id
            || self.subject_class != p.state.subject_class
            || self.subject_digest != p.subject_digest
            || self.objective_digest != p.objective_digest
            || self.registry_digest.is_zero()
            || self.units_digest.is_zero()
            || self.axes[0] == self.axes[1]
            || self.axes.iter().any(|a| a.as_str().len() > 256)
        {
            return Err(NduPreferenceAdoptionErrorV1::Binding("frozen mapping"));
        }
        let mut result = [FixedQ32::ZERO; 2];
        for (i, axis) in self.axes.iter().enumerate() {
            result[i] = p
                .state
                .values
                .iter()
                .find(|v| &v.axis == axis)
                .ok_or(NduPreferenceAdoptionErrorV1::Binding(
                    "missing preference axis",
                ))?
                .value;
        }
        Ok(result)
    }
}

/// Caller-established prepaid read/verification contract. The real read must
/// complete at this already-accounted point; this is not payment authentication.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NduPreferenceReadAccountingV1 {
    pub owner_epoch_digest: Digest32,
    pub accounting_manifest_digest: Digest32,
    pub clock_contract_digest: Digest32,
    pub receipt_digest: Digest32,
    pub clock: u8,
    pub paid_cost: FixedQ32,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NduPreferenceReadEndV1 {
    pub written_bytes: usize,
    pub reached_eof: bool,
    pub accounting: NduPreferenceReadAccountingV1,
}
#[derive(Debug)]
pub struct NduPreferenceReadFailureV1 {
    pub written_bytes: usize,
    pub cause: NduHardeningError,
}

/// Implementers use an existing host read capability and bounded I/O. They must
/// report the actual returned prefix even on failure, honor control, and report
/// the genuine accounted completion point. No default success implementation.
pub trait NduPreferenceReadPortV1: NduProjectionArtifactPort {
    fn read_into(
        &self,
        artifact: &NduDurableProjectionArtifactV2,
        destination: &mut [u8],
        control: &WorkControlV1,
    ) -> Result<NduPreferenceReadEndV1, NduPreferenceReadFailureV1>;
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NduPreferenceIntentV1 {
    pub identity: Digest32,
    pub artifact: NduDurableProjectionArtifactV2,
    pub payload: NduPreferencePayloadV1,
    pub accounting: NduPreferenceReadAccountingV1,
}

/// One attempted adoption, with monotone conservative structural work. It has
/// no reset API. Returned bytes and claim/entry observations survive rejection.
/// A claim digest or entry counter is audit evidence, never authority or refund.
#[derive(Debug, Default)]
pub struct NduPreferenceWorkV1 {
    pub(crate) charged_units: u64,
    pub(crate) owner_entries: u32,
    pub(crate) availability_attempts: u32,
    pub(crate) read_attempts: u32,
    pub(crate) read_returns: u32,
    pub(crate) returned_prefix: Vec<u8>,
    pub(crate) availability: Option<Digest32>,
    pub(crate) read_end: Option<NduPreferenceReadEndV1>,
    pub(crate) read_failure: Option<NduPreferenceReadFailureV1>,
    pub(crate) claimed_token_witness_sha256: Option<[u8; 32]>,
    pub(crate) consumer_entries: u32,
}
impl NduPreferenceWorkV1 {
    pub(crate) fn begin(
        &mut self,
        control: &WorkControlV1,
    ) -> Result<(), NduPreferenceAdoptionErrorV1> {
        if self.charged_units != 0 {
            return Err(NduPreferenceAdoptionErrorV1::Binding("work already used"));
        }
        self.charged_units = COPY_WORK;
        control
            .checkpoint(self.charged_units)
            .map_err(NduPreferenceAdoptionErrorV1::Control)
    }
    pub(crate) fn enter_owner(&mut self) -> Result<(), NduPreferenceAdoptionErrorV1> {
        if self.charged_units != COPY_WORK || self.owner_entries != 0 {
            return Err(NduPreferenceAdoptionErrorV1::Binding(
                "owner entry requires unused begun work",
            ));
        }
        self.owner_entries = 1;
        Ok(())
    }
    pub fn owner_entries(&self) -> u32 {
        self.owner_entries
    }
    pub fn charged_units(&self) -> u64 {
        self.charged_units
    }
    pub fn availability_attempts(&self) -> u32 {
        self.availability_attempts
    }
    pub fn read_attempts(&self) -> u32 {
        self.read_attempts
    }
    pub fn read_returns(&self) -> u32 {
        self.read_returns
    }
    /// A normal return exposes the reported, bounded prefix. If read_attempts
    /// is one while read_returns is zero and read_failure is None, a caught
    /// unwind leaves the full unvalidated writable buffer here (including its
    /// initial zero padding). Neither that frame nor its length establishes EOF
    /// or a successful read; no returned byte count exists for an unwind.
    pub fn returned_prefix(&self) -> &[u8] {
        &self.returned_prefix
    }
    pub fn availability_receipt(&self) -> Option<Digest32> {
        self.availability
    }
    pub fn read_end(&self) -> Option<NduPreferenceReadEndV1> {
        self.read_end
    }
    pub fn read_failure(&self) -> Option<&NduPreferenceReadFailureV1> {
        self.read_failure.as_ref()
    }
    pub fn claimed_token_witness_sha256(&self) -> Option<[u8; 32]> {
        self.claimed_token_witness_sha256
    }
    pub fn consumer_entries(&self) -> u32 {
        self.consumer_entries
    }
}

/// Borrowed execution inputs, not an authority wrapper. Only the original
/// FinalUseAuthority can turn signed into its real non-cloneable token.
pub struct NduPreferenceUseV1<'a> {
    pub intent: &'a NduPreferenceIntentV1,
    pub signed: &'a SignedFinalUseGrant,
    pub reader: &'a dyn NduPreferenceReadPortV1,
    pub control: &'a WorkControlV1,
    pub work: &'a mut NduPreferenceWorkV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NduPreferenceAssuranceV1 {
    CallerDeclared,
    ExternalAuthorized,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct AdoptedPreference {
    pub mapping: NduPreferenceMappingV1,
    pub payload: NduPreferencePayloadV1,
    pub selected_entry: Digest32,
    pub owner_scope: Digest32,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NduPreferenceAdoptionReceiptV1 {
    pub old_state_digest: Digest32,
    pub new_state_digest: Digest32,
    pub new_revision: u64,
    pub selected_entry: Digest32,
    pub payload_digest: Digest32,
    pub axes_q32: [FixedQ32; 2],
}

pub(crate) fn put_id(bytes: &mut Vec<u8>, id: &StableId) {
    bytes.extend_from_slice(&(id.as_str().len() as u32).to_be_bytes());
    bytes.extend_from_slice(id.as_str().as_bytes());
}

pub(crate) fn read_exact_preference(
    intent: &NduPreferenceIntentV1,
    reader: &dyn NduPreferenceReadPortV1,
    control: &WorkControlV1,
    work: &mut NduPreferenceWorkV1,
) -> Result<PreferenceState, NduPreferenceAdoptionErrorV1> {
    let expected = intent.payload.canonical_bytes()?;
    if intent.artifact.size_bytes() != expected.len() as u64
        || intent.artifact.projection_digest() != Digest32::of_bytes(&expected)
    {
        return Err(NduPreferenceAdoptionErrorV1::Binding(
            "artifact bytes binding",
        ));
    }
    control
        .checkpoint(work.charged_units)
        .map_err(NduPreferenceAdoptionErrorV1::Control)?;
    work.availability_attempts = 1;
    work.availability = Some(
        reader
            .verify_available(&intent.artifact)
            .map_err(NduPreferenceAdoptionErrorV1::Read)?,
    );
    // Own the writable frame before entering the external callback. Moving a
    // local buffer only after its return would discard partial writes on unwind.
    work.returned_prefix = vec![0_u8; expected.len() + 1];
    work.read_attempts = 1;
    match reader.read_into(&intent.artifact, &mut work.returned_prefix, control) {
        Ok(end) => {
            work.read_returns = 1;
            work.returned_prefix
                .truncate(end.written_bytes.min(work.returned_prefix.len()));
            work.read_end = Some(end);
            if end.written_bytes != expected.len()
                || !end.reached_eof
                || end.accounting != intent.accounting
            {
                return Err(NduPreferenceAdoptionErrorV1::Binding(
                    "read length/eof/accounting",
                ));
            }
        }
        Err(failure) => {
            work.returned_prefix
                .truncate(failure.written_bytes.min(work.returned_prefix.len()));
            work.read_failure = Some(failure);
            return Err(NduPreferenceAdoptionErrorV1::Binding(
                "read failed; retained prefix",
            ));
        }
    }
    control
        .checkpoint(work.charged_units)
        .map_err(NduPreferenceAdoptionErrorV1::Control)?;
    if work.returned_prefix != expected
        || Digest32::of_bytes(&work.returned_prefix) != intent.artifact.projection_digest()
    {
        return Err(NduPreferenceAdoptionErrorV1::Binding(
            "exact payload mismatch",
        ));
    }
    Ok(intent.payload.state.clone())
}
