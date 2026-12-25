//! Actual full-head decoder for an owner-selected accepted consumption prefix.
//! This is a historical numerical evaluation, not a new CURRENT selection.
use crate::LoadedSequenceHeadV1;
use crate::MemDirectCandidateEncoderV1;
use crate::MemDirectParameterErrorV1;
use crate::SequenceArtifactErrorV1;
use codex_hepta_neuron::CellMemCreditAcceptedPrefixV1;
use codex_hepta_neuron::CellMemExactLossErrorV1;
use codex_hepta_neuron::CellMemExactLossNativeReturnV1;
use codex_hepta_neuron::CellMemExactLossReceiptV1;
use codex_hepta_neuron::CellMemExactLossRequestV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[derive(Debug)]
pub enum MemDirectLossErrorV1 {
    Artifact(SequenceArtifactErrorV1),
    Candidate(MemDirectParameterErrorV1),
    Numerical(CellMemExactLossErrorV1),
    Binding,
    Overflow,
}
impl std::fmt::Display for MemDirectLossErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "exact accepted-prefix loss rejected: {self:?}")
    }
}
impl std::error::Error for MemDirectLossErrorV1 {}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemDirectLossInputV1 {
    prefix: CellMemCreditAcceptedPrefixV1,
    request: CellMemExactLossRequestV1,
    before_loss_q48: i128,
    after_loss_q48: i128,
}
impl MemDirectLossInputV1 {
    /// The opaque prefix must come from the original actual owner. This function
    /// decodes its held historical parent; it never reloads a newer CURRENT.
    pub fn from_accepted_prefix(
        prefix: CellMemCreditAcceptedPrefixV1,
        library: Digest32,
    ) -> Result<Self, MemDirectLossErrorV1> {
        let candidate = prefix.candidate();
        let parent = candidate.parameters();
        let before =
            LoadedSequenceHeadV1::decode(parent.head_bytes(), parent.head_content_digest())
                .map_err(MemDirectLossErrorV1::Artifact)?;
        let expected = MemDirectCandidateEncoderV1
            .encode_checked(parent, prefix.cumulative_credit_q24(), prefix.eta_q24())
            .map_err(MemDirectLossErrorV1::Candidate)?;
        // Exact encoder Eq preserves every non-bias field and its real recipe;
        // equal bias or semantic digest alone is insufficient.
        if expected.as_slice() != candidate.candidate_head_bytes() {
            return Err(MemDirectLossErrorV1::Binding);
        }
        let candidate_digest = Digest32::of_bytes(candidate.candidate_head_bytes());
        let after =
            LoadedSequenceHeadV1::decode(candidate.candidate_head_bytes(), candidate_digest)
                .map_err(MemDirectLossErrorV1::Artifact)?;
        let mut context = b"hepta.mem.direct-quarter.accepted-prefix-loss.v1\0".to_vec();
        for digest in [
            prefix.identity(),
            parent.identity(),
            parent.head_content_digest(),
            candidate_digest,
            library,
        ] {
            context.extend_from_slice(digest.as_array());
        }
        let n = u64::try_from(prefix.use_count()).map_err(|_| MemDirectLossErrorV1::Overflow)?;
        let request = CellMemExactLossRequestV1::new(
            library,
            Digest32::of_bytes(&context),
            n,
            before.head().bias_q24(),
            after.head().bias_q24(),
            prefix.target_sum_q24(),
        )
        .map_err(MemDirectLossErrorV1::Numerical)?;
        let loss = |bias: i64| -> Result<i128, MemDirectLossErrorV1> {
            let m = i128::from(bias / 4);
            let square_term = m
                .checked_mul(m)
                .and_then(|value| value.checked_mul(i128::from(n)))
                .ok_or(MemDirectLossErrorV1::Overflow)?;
            let cross = m
                .checked_mul(2)
                .and_then(|value| value.checked_mul(prefix.target_sum_q24()))
                .ok_or(MemDirectLossErrorV1::Overflow)?;
            let numerator = square_term
                .checked_sub(cross)
                .and_then(|value| value.checked_add(prefix.target_square_sum_q48()))
                .ok_or(MemDirectLossErrorV1::Overflow)?;
            if !(0..=(1_i128 << 54)).contains(&numerator) {
                return Err(MemDirectLossErrorV1::Binding);
            }
            Ok(numerator)
        };
        let before_loss_q48 = loss(before.head().bias_q24())?;
        let after_loss_q48 = loss(after.head().bias_q24())?;
        Ok(Self {
            prefix,
            request,
            before_loss_q48,
            after_loss_q48,
        })
    }
    pub fn prefix(&self) -> &CellMemCreditAcceptedPrefixV1 {
        &self.prefix
    }
    pub fn request(&self) -> &CellMemExactLossRequestV1 {
        &self.request
    }
    pub fn before_loss_numerator_q48(&self) -> i128 {
        self.before_loss_q48
    }
    pub fn after_loss_numerator_q48(&self) -> i128 {
        self.after_loss_q48
    }
    /// Caller retains the original return first and separately rechecks the
    /// original owner's observation frontier. This method dispatches nothing.
    pub fn validate_return(
        &self,
        raw: &CellMemExactLossNativeReturnV1,
    ) -> Result<MemDirectLossReceiptV1, MemDirectLossErrorV1> {
        let numerical = self
            .request
            .validate_return(raw)
            .map_err(MemDirectLossErrorV1::Numerical)?;
        let difference = self
            .after_loss_q48
            .checked_sub(self.before_loss_q48)
            .ok_or(MemDirectLossErrorV1::Overflow)?;
        if difference != i128::from(numerical.numerator_q48()) {
            return Err(MemDirectLossErrorV1::Binding);
        }
        Ok(MemDirectLossReceiptV1 {
            input: self.clone(),
            numerical,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemDirectLossReceiptV1 {
    input: MemDirectLossInputV1,
    numerical: CellMemExactLossReceiptV1,
}
impl MemDirectLossReceiptV1 {
    pub fn input(&self) -> &MemDirectLossInputV1 {
        &self.input
    }
    pub fn numerical(&self) -> &CellMemExactLossReceiptV1 {
        &self.numerical
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}
