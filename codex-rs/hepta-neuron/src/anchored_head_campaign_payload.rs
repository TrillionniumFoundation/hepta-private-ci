//! Read-only publication payload for a fixed-anchor campaign revision.
//!
//! An external payload pin and artifact owner authenticate use. Decoding checks
//! declared window/partition identities, the numerical anchor and represented
//! head. It does not restore or re-solve training statistics, authenticate source
//! permission, or prove parent history. The retained step norm is bounded here;
//! its relationship to the previous head remains a host lineage obligation.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::AnchoredCellHeadCampaignV1;
use crate::AnchoredHeadPriorV1;
use crate::CellHeadLearningDeclarationV1;
use crate::CellHeadPayloadErrorV1;
use crate::CellHeadV1;
use crate::HeadLearningContractV1;
use crate::MAX_HEAD_STATISTICS_WINDOW_PARTITIONS_V1;
use crate::anchored_head_ridge_objective_v1;

const SCHEMA: &str = "hepta.cell-head.fixed-anchor-payload.v1";
const MAX_PAYLOAD_BYTES: usize = 256 * 1024;
type Error = CellHeadPayloadErrorV1;

pub fn cell_head_campaign_payload_schema_v1() -> Digest32 {
    Digest32::of_bytes(SCHEMA.as_bytes())
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Payload {
    schema: String,
    authority: String,
    campaign_digest: [u8; 32],
    parent_campaign_digest: [u8; 32],
    window_digest: [u8; 32],
    solver_digest: Option<[u8; 32]>,
    lambda_q24: i64,
    maximum_anchor_delta_l2_q24: u64,
    maximum_step_delta_l2_q24: u64,
    step_squared_l2_q48: u128,
    semantic_owner_record_digest: [u8; 32],
    source_head_digest: [u8; 32],
    contract: Contract,
    window: Window,
    anchor: Head,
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
struct Window {
    window_id: String,
    maximum_partitions: usize,
    revision: u64,
    parent_digest: [u8; 32],
    partitions: Vec<Partition>,
    statistics_digest: Option<[u8; 32]>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Partition {
    partition_id: String,
    source_binding_digest: [u8; 32],
    statistics_digest: [u8; 32],
    digest: [u8; 32],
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

impl From<&CellHeadV1> for Head {
    fn from(head: &CellHeadV1) -> Self {
        Self {
            cell_id: head.cell_id().as_str().to_owned(),
            generation: head.generation().get(),
            head_digest: head.head_digest().into_array(),
            weights_q24: head.weights_q24().to_vec(),
            bias_q24: head.bias_q24().to_vec(),
            abstain_threshold_q24: head.abstain_threshold_q24(),
        }
    }
}

impl Head {
    fn decode(self, contract: &HeadLearningContractV1) -> Result<CellHeadV1, Error> {
        CellHeadV1::new(
            StableId::new(self.cell_id).map_err(|_| Error::Contract)?,
            Generation::new(self.generation).map_err(|_| Error::Contract)?,
            contract.encoder_digest,
            Digest32::from_array(self.head_digest),
            contract.feature_width,
            contract.action_ids.len(),
            self.weights_q24,
            self.bias_q24,
            self.abstain_threshold_q24,
        )
        .map_err(Error::Head)
    }
}

/// Serialize a real non-initial revision, including an empty restored revision.
/// This is an inference artifact, not a resumable training checkpoint.
pub fn encode_cell_head_campaign_payload_v1(
    campaign: &AnchoredCellHeadCampaignV1,
) -> Result<Vec<u8>, Error> {
    let declaration = campaign.anchor_declaration();
    let contract = &declaration.contract;
    let window = campaign.window();
    let limits = campaign.limits();
    let partitions = window
        .partitions()
        .map(|partition| {
            Ok(Partition {
                partition_id: partition.partition_id().as_str().to_owned(),
                source_binding_digest: partition.source_binding_digest().into_array(),
                statistics_digest: partition
                    .statistics()
                    .digest()
                    .map_err(|_| Error::Contract)?
                    .into_array(),
                digest: partition.digest().into_array(),
            })
        })
        .collect::<Result<Vec<_>, Error>>()?;
    let wire = Payload {
        schema: SCHEMA.to_owned(),
        authority: "DENY_ALL".to_owned(),
        campaign_digest: campaign.digest().into_array(),
        parent_campaign_digest: campaign.parent_digest().into_array(),
        window_digest: window.digest().into_array(),
        solver_digest: campaign.solution().map(|x| x.candidate_digest.into_array()),
        lambda_q24: campaign.lambda_q24(),
        maximum_anchor_delta_l2_q24: limits.maximum_anchor_delta_l2_q24,
        maximum_step_delta_l2_q24: limits.maximum_step_delta_l2_q24,
        step_squared_l2_q48: campaign.step_squared_l2_q48(),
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
        window: Window {
            window_id: window.window_id().as_str().to_owned(),
            maximum_partitions: window.maximum_partitions(),
            revision: window.revision(),
            parent_digest: window.parent_digest().into_array(),
            partitions,
            statistics_digest: window
                .statistics()
                .map(|s| s.digest().map(codex_hepta_types::Digest32::into_array))
                .transpose()
                .map_err(|_| Error::Contract)?,
        },
        anchor: campaign.anchor_head().into(),
        head: campaign.head().into(),
    };
    let bytes = serde_json::to_vec(&wire).map_err(|_| Error::Encoding)?;
    LoadedAnchoredCellHeadPayloadV1::from_payload(&bytes, Digest32::of_bytes(&bytes))?;
    Ok(bytes)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LoadedAnchoredCellHeadPayloadV1 {
    declaration: CellHeadLearningDeclarationV1,
    anchor: CellHeadV1,
    head: CellHeadV1,
    campaign_digest: Digest32,
    parent_campaign_digest: Digest32,
    window_digest: Digest32,
    statistics_digest: Option<Digest32>,
    partition_source_bindings: Vec<(StableId, Digest32)>,
    payload_digest: Digest32,
}

impl LoadedAnchoredCellHeadPayloadV1 {
    pub fn from_payload(bytes: &[u8], expected_payload_digest: Digest32) -> Result<Self, Error> {
        if bytes.is_empty() || bytes.len() > MAX_PAYLOAD_BYTES {
            return Err(Error::Bounds);
        }
        if expected_payload_digest.is_zero() || Digest32::of_bytes(bytes) != expected_payload_digest
        {
            return Err(Error::PayloadDigest);
        }
        let wire: Payload = serde_json::from_slice(bytes).map_err(|_| Error::Encoding)?;
        if serde_json::to_vec(&wire).map_err(|_| Error::Encoding)? != bytes {
            return Err(Error::Encoding);
        }
        let owner = Digest32::from_array(wire.semantic_owner_record_digest);
        let source = Digest32::from_array(wire.source_head_digest);
        let parent = Digest32::from_array(wire.parent_campaign_digest);
        let window_digest = Digest32::from_array(wire.window_digest);
        let statistics_digest = wire.window.statistics_digest.map(Digest32::from_array);
        let solver = wire.solver_digest.map(Digest32::from_array);
        if wire.schema != SCHEMA
            || wire.authority != "DENY_ALL"
            || [owner, source, parent, window_digest]
                .iter()
                .any(|x| x.is_zero())
            || statistics_digest.is_some_and(codex_hepta_types::Digest32::is_zero)
            || solver.is_some_and(codex_hepta_types::Digest32::is_zero)
            || solver.is_some() != statistics_digest.is_some()
            || wire.contract.generation.checked_add(wire.window.revision)
                != Some(wire.head.generation)
        {
            return Err(Error::Contract);
        }
        let contract = HeadLearningContractV1 {
            encoder_digest: Digest32::from_array(wire.contract.encoder_digest),
            feature_schema_digest: Digest32::from_array(wire.contract.feature_schema_digest),
            normalization_digest: Digest32::from_array(wire.contract.normalization_digest),
            target_units_digest: Digest32::from_array(wire.contract.target_units_digest),
            objective_digest: Digest32::from_array(wire.contract.objective_digest),
            prior_digest: Digest32::from_array(wire.contract.prior_digest),
            generation: Generation::new(wire.contract.generation).map_err(|_| Error::Contract)?,
            feature_width: wire.contract.feature_width,
            action_ids: wire
                .contract
                .action_ids
                .into_iter()
                .map(|id| StableId::new(id).map_err(|_| Error::Contract))
                .collect::<Result<_, _>>()?,
        };
        let contract_digest = contract.digest().map_err(|_| Error::Contract)?;
        if contract.objective_digest != anchored_head_ridge_objective_v1()
            || wire.window.checked_digest(contract_digest)? != window_digest
        {
            return Err(Error::Contract);
        }
        let partition_source_bindings = wire
            .window
            .partitions
            .into_iter()
            .map(|partition| {
                Ok((
                    StableId::new(partition.partition_id).map_err(|_| Error::Contract)?,
                    Digest32::from_array(partition.source_binding_digest),
                ))
            })
            .collect::<Result<Vec<_>, Error>>()?;
        let anchor = wire.anchor.decode(&contract)?;
        let head = wire.head.decode(&contract)?;
        contract
            .require_head(&anchor)
            .map_err(|_| Error::Contract)?;
        let prior = AnchoredHeadPriorV1::from_cell_head(
            &anchor,
            contract.action_ids.clone(),
            wire.lambda_q24,
        )
        .map_err(|_| Error::Contract)?;
        let action_words = head.input_width() * head.action_width();
        if source != anchor.head_digest()
            || prior.digest() != contract.prior_digest
            || head.cell_id() != anchor.cell_id()
            || head.abstain_threshold_q24() != anchor.abstain_threshold_q24()
            || head.weights_q24()[action_words..] != anchor.weights_q24()[action_words..]
            || head.bias_q24()[head.action_width()..] != anchor.bias_q24()[anchor.action_width()..]
        {
            return Err(Error::Contract);
        }
        let anchor_squared = head
            .weights_q24()
            .iter()
            .chain(head.bias_q24())
            .zip(anchor.weights_q24().iter().chain(anchor.bias_q24()))
            .map(|(new, old)| (i128::from(*new) - i128::from(*old)).unsigned_abs().pow(2))
            .sum::<u128>();
        if anchor_squared > u128::from(wire.maximum_anchor_delta_l2_q24).pow(2)
            || wire.step_squared_l2_q48 > u128::from(wire.maximum_step_delta_l2_q24).pow(2)
            || (statistics_digest.is_none() && anchor_squared != 0)
        {
            return Err(Error::Contract);
        }
        if let Some(statistics) = statistics_digest {
            let mut identity = b"hepta.head-ridge.candidate.q24.v1\0".to_vec();
            identity.extend_from_slice(contract_digest.as_array());
            identity.extend_from_slice(statistics.as_array());
            identity.extend_from_slice(&wire.maximum_anchor_delta_l2_q24.to_be_bytes());
            for (weights, bias) in head
                .weights_q24()
                .chunks_exact(head.input_width())
                .zip(head.bias_q24())
                .take(head.action_width())
            {
                for word in weights.iter().chain(std::iter::once(bias)) {
                    identity.extend_from_slice(&word.to_be_bytes());
                }
            }
            if Some(Digest32::of_bytes(&identity)) != solver {
                return Err(Error::CandidateDigest);
            }
        }
        let mut identity = Digest32Builder::default();
        identity.update(b"hepta.cell-head.fixed-anchor-campaign.v1\0");
        for pin in [
            anchor.head_digest(),
            owner,
            window_digest,
            head.head_digest(),
            parent,
        ] {
            identity.update(pin.as_array());
        }
        identity.update(&wire.maximum_anchor_delta_l2_q24.to_be_bytes());
        identity.update(&wire.maximum_step_delta_l2_q24.to_be_bytes());
        identity.update(&wire.step_squared_l2_q48.to_be_bytes());
        match solver {
            Some(pin) => {
                identity.update(&[1]);
                identity.update(pin.as_array());
            }
            None => identity.update(&[0]),
        }
        let campaign_digest = Digest32::from_array(wire.campaign_digest);
        if identity.finish() != campaign_digest {
            return Err(Error::CandidateDigest);
        }
        Ok(Self {
            declaration: CellHeadLearningDeclarationV1 {
                semantic_owner_record_digest: owner,
                source_head_digest: source,
                contract,
            },
            anchor,
            head,
            campaign_digest,
            parent_campaign_digest: parent,
            window_digest,
            statistics_digest,
            partition_source_bindings,
            payload_digest: expected_payload_digest,
        })
    }

    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }
    pub fn anchor_head(&self) -> &CellHeadV1 {
        &self.anchor
    }
    pub fn declaration(&self) -> &CellHeadLearningDeclarationV1 {
        &self.declaration
    }
    pub fn campaign_digest(&self) -> Digest32 {
        self.campaign_digest
    }
    pub fn parent_campaign_digest(&self) -> Digest32 {
        self.parent_campaign_digest
    }
    pub fn window_digest(&self) -> Digest32 {
        self.window_digest
    }
    pub fn statistics_digest(&self) -> Option<Digest32> {
        self.statistics_digest
    }
    pub fn partition_source_bindings(
        &self,
    ) -> impl ExactSizeIterator<Item = (&StableId, Digest32)> {
        self.partition_source_bindings
            .iter()
            .map(|(id, pin)| (id, *pin))
    }
    pub fn payload_digest(&self) -> Digest32 {
        self.payload_digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl Window {
    fn checked_digest(&self, contract_digest: Digest32) -> Result<Digest32, Error> {
        let window_id = StableId::new(self.window_id.clone()).map_err(|_| Error::Contract)?;
        if !(1..=MAX_HEAD_STATISTICS_WINDOW_PARTITIONS_V1).contains(&self.maximum_partitions)
            || self.partitions.len() > self.maximum_partitions
            || self.revision == 0
            || Digest32::from_array(self.parent_digest).is_zero()
            || self.partitions.is_empty() != self.statistics_digest.is_none()
        {
            return Err(Error::Contract);
        }
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.head-statistics.window.v1\0");
        framed(&mut digest, window_id.as_str().as_bytes());
        digest.update(contract_digest.as_array());
        digest.update(&(self.maximum_partitions as u64).to_be_bytes());
        digest.update(&self.revision.to_be_bytes());
        digest.update(&self.parent_digest);
        digest.update(&(self.partitions.len() as u64).to_be_bytes());
        let mut previous: Option<StableId> = None;
        for partition in &self.partitions {
            let id = StableId::new(partition.partition_id.clone()).map_err(|_| Error::Contract)?;
            let pin = Digest32::from_array(partition.digest);
            let source = Digest32::from_array(partition.source_binding_digest);
            let statistics = Digest32::from_array(partition.statistics_digest);
            if previous.as_ref().is_some_and(|last| last >= &id)
                || [pin, source, statistics].iter().any(|d| d.is_zero())
            {
                return Err(Error::Contract);
            }
            let mut partition_identity = Digest32Builder::default();
            partition_identity.update(b"hepta.head-statistics.partition.v1\0");
            framed(&mut partition_identity, id.as_str().as_bytes());
            partition_identity.update(source.as_array());
            partition_identity.update(statistics.as_array());
            if partition_identity.finish() != pin {
                return Err(Error::Contract);
            }
            previous = Some(id);
            digest.update(pin.as_array());
        }
        match self.statistics_digest {
            Some(pin) => {
                digest.update(&[1]);
                digest.update(&pin);
            }
            None => digest.update(&[0]),
        }
        Ok(digest.finish())
    }
}

fn framed(digest: &mut Digest32Builder, bytes: &[u8]) {
    digest.update(&(bytes.len() as u64).to_be_bytes());
    digest.update(bytes);
}

#[cfg(test)]
#[path = "anchored_head_campaign_payload_tests.rs"]
mod tests;
