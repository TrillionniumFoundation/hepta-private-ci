//! Bounded payload for a previously computed ridge CellHead successor.
//!
//! An external owner supplies the exact payload digest. Decoding checks the
//! numerical head and its declared identities; it does not authenticate source
//! permission, re-solve training statistics, or grant selection/effect authority.

use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::CellHeadError;
use crate::CellHeadLearningDeclarationV1;
use crate::CellHeadRidgeCandidateV1;
use crate::CellHeadV1;
use crate::HeadLearningContractV1;
use crate::anchored_head_ridge_objective_v1;

const SCHEMA: &str = "hepta.cell-head.ridge-payload.v1";
const MAX_PAYLOAD_BYTES: usize = 64 * 1024;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadPayloadErrorV1 {
    Bounds,
    PayloadDigest,
    Encoding,
    Contract,
    CandidateDigest,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadPayloadErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for CellHeadPayloadErrorV1 {}

pub fn cell_head_ridge_payload_schema_v1() -> Digest32 {
    Digest32::of_bytes(SCHEMA.as_bytes())
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Payload {
    schema: String,
    authority: String,
    candidate_digest: [u8; 32],
    solver_digest: [u8; 32],
    statistics_digest: [u8; 32],
    maximum_delta_l2_q24: u64,
    semantic_owner_record_digest: [u8; 32],
    source_head_digest: [u8; 32],
    contract: Contract,
    head: Head,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Contract {
    encoder_digest: [u8; 32],
    feature_schema_digest: [u8; 32],
    normalization_digest: [u8; 32],
    target_units_digest: [u8; 32],
    objective_digest: [u8; 32],
    prior_digest: [u8; 32],
    generation: u64,
    feature_width: usize,
    action_ids: Vec<String>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Head {
    cell_id: String,
    generation: u64,
    head_digest: [u8; 32],
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}

/// A bounded immutable read-only model loaded against an externally retained pin.
/// The declaration remains a reference to host-owned semantic/source records.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LoadedCellHeadPayloadV1 {
    declaration: CellHeadLearningDeclarationV1,
    head: CellHeadV1,
    candidate_digest: Digest32,
    statistics_digest: Digest32,
    payload_digest: Digest32,
}

/// Serialize only a real candidate emitted by the source-head ridge bridge.
pub fn encode_cell_head_ridge_payload_v1(
    candidate: &CellHeadRidgeCandidateV1,
) -> Result<Vec<u8>, CellHeadPayloadErrorV1> {
    let declaration = candidate.declaration();
    let contract = &declaration.contract;
    let head = candidate.head();
    let wire = Payload {
        schema: SCHEMA.to_owned(),
        authority: "DENY_ALL".to_owned(),
        candidate_digest: candidate.candidate_digest().into_array(),
        solver_digest: candidate.solution().candidate_digest.into_array(),
        statistics_digest: candidate.solution().statistics_digest.into_array(),
        maximum_delta_l2_q24: candidate.maximum_delta_l2_q24(),
        semantic_owner_record_digest: declaration.semantic_owner_record_digest.into_array(),
        source_head_digest: declaration.source_head_digest.into_array(),
        contract: Contract {
            encoder_digest: contract.encoder_digest.into_array(),
            feature_schema_digest: contract.feature_schema_digest.into_array(),
            normalization_digest: contract.normalization_digest.into_array(),
            target_units_digest: contract.target_units_digest.into_array(),
            objective_digest: contract.objective_digest.into_array(),
            prior_digest: contract.prior_digest.into_array(),
            generation: contract.generation.get(),
            feature_width: contract.feature_width,
            action_ids: contract
                .action_ids
                .iter()
                .map(|id| id.as_str().to_owned())
                .collect(),
        },
        head: Head {
            cell_id: head.cell_id().as_str().to_owned(),
            generation: head.generation().get(),
            head_digest: head.head_digest().into_array(),
            weights_q24: head.weights_q24().to_vec(),
            bias_q24: head.bias_q24().to_vec(),
            abstain_threshold_q24: head.abstain_threshold_q24(),
        },
    };
    let bytes = serde_json::to_vec(&wire).map_err(|_| CellHeadPayloadErrorV1::Encoding)?;
    if bytes.len() > MAX_PAYLOAD_BYTES {
        return Err(CellHeadPayloadErrorV1::Bounds);
    }
    Ok(bytes)
}

impl LoadedCellHeadPayloadV1 {
    pub fn from_payload(
        bytes: &[u8],
        expected_payload_digest: Digest32,
    ) -> Result<Self, CellHeadPayloadErrorV1> {
        use CellHeadPayloadErrorV1 as E;
        if bytes.is_empty() || bytes.len() > MAX_PAYLOAD_BYTES {
            return Err(E::Bounds);
        }
        if expected_payload_digest.is_zero() || Digest32::of_bytes(bytes) != expected_payload_digest
        {
            return Err(E::PayloadDigest);
        }
        let wire: Payload = serde_json::from_slice(bytes).map_err(|_| E::Encoding)?;
        if serde_json::to_vec(&wire).map_err(|_| E::Encoding)? != bytes {
            return Err(E::Encoding);
        }
        let owner = Digest32::from_array(wire.semantic_owner_record_digest);
        let source = Digest32::from_array(wire.source_head_digest);
        let solver = Digest32::from_array(wire.solver_digest);
        let statistics_digest = Digest32::from_array(wire.statistics_digest);
        if wire.schema != SCHEMA
            || wire.authority != "DENY_ALL"
            || [owner, source, solver, statistics_digest]
                .iter()
                .any(|x| x.is_zero())
            || wire.contract.generation.checked_add(1) != Some(wire.head.generation)
        {
            return Err(E::Contract);
        }
        let contract = HeadLearningContractV1 {
            encoder_digest: Digest32::from_array(wire.contract.encoder_digest),
            feature_schema_digest: Digest32::from_array(wire.contract.feature_schema_digest),
            normalization_digest: Digest32::from_array(wire.contract.normalization_digest),
            target_units_digest: Digest32::from_array(wire.contract.target_units_digest),
            objective_digest: Digest32::from_array(wire.contract.objective_digest),
            prior_digest: Digest32::from_array(wire.contract.prior_digest),
            generation: Generation::new(wire.contract.generation).map_err(|_| E::Contract)?,
            feature_width: wire.contract.feature_width,
            action_ids: wire
                .contract
                .action_ids
                .into_iter()
                .map(|id| StableId::new(id).map_err(|_| E::Contract))
                .collect::<Result<_, _>>()?,
        };
        let contract_digest = contract.digest().map_err(|_| E::Contract)?;
        if contract.objective_digest != anchored_head_ridge_objective_v1() {
            return Err(E::Contract);
        }
        let head = CellHeadV1::new(
            StableId::new(wire.head.cell_id).map_err(|_| E::Contract)?,
            Generation::new(wire.head.generation).map_err(|_| E::Contract)?,
            contract.encoder_digest,
            Digest32::from_array(wire.head.head_digest),
            contract.feature_width,
            contract.action_ids.len(),
            wire.head.weights_q24,
            wire.head.bias_q24,
            wire.head.abstain_threshold_q24,
        )
        .map_err(E::Head)?;
        let mut solve_identity = b"hepta.head-ridge.candidate.q24.v1\0".to_vec();
        solve_identity.extend_from_slice(contract_digest.as_array());
        solve_identity.extend_from_slice(statistics_digest.as_array());
        solve_identity.extend_from_slice(&wire.maximum_delta_l2_q24.to_be_bytes());
        for (weights, bias) in head
            .weights_q24()
            .chunks_exact(head.input_width())
            .zip(head.bias_q24())
            .take(head.action_width())
        {
            for word in weights.iter().chain(std::iter::once(bias)) {
                solve_identity.extend_from_slice(&word.to_be_bytes());
            }
        }
        if Digest32::of_bytes(&solve_identity) != solver {
            return Err(E::CandidateDigest);
        }
        let mut identity = b"hepta.cell-head.ridge-successor.v1\0".to_vec();
        for digest in [owner, source, contract_digest, solver, head.head_digest()] {
            identity.extend_from_slice(digest.as_array());
        }
        let candidate_digest = Digest32::from_array(wire.candidate_digest);
        if Digest32::of_bytes(&identity) != candidate_digest {
            return Err(E::CandidateDigest);
        }
        Ok(Self {
            declaration: CellHeadLearningDeclarationV1 {
                semantic_owner_record_digest: owner,
                source_head_digest: source,
                contract,
            },
            head,
            candidate_digest,
            statistics_digest,
            payload_digest: expected_payload_digest,
        })
    }

    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }
    pub fn declaration(&self) -> &CellHeadLearningDeclarationV1 {
        &self.declaration
    }
    pub fn candidate_digest(&self) -> Digest32 {
        self.candidate_digest
    }
    pub fn statistics_digest(&self) -> Digest32 {
        self.statistics_digest
    }
    pub fn payload_digest(&self) -> Digest32 {
        self.payload_digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[cfg(test)]
#[path = "cell_head_payload_tests.rs"]
mod tests;
