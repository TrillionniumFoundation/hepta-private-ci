use crate::FrozenScalarCreditMaterialV1 as Material;
use crate::request_wire::RequestWire;
use crate::request_wire::generation;
use crate::request_wire::id;
use crate::request_wire::{self};
use codex_hepta_head_candidate_research::ActionWeightV1;
use codex_hepta_head_candidate_research::ScalarCreditRowV1;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::PlasticityTrustRegionV1;
use codex_hepta_neuron::TemporalCreditContractV1;
use codex_hepta_source_admission_research::AdmittedHeadSourceReceiptV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

#[derive(Serialize, Deserialize)]
struct SourceWire([[u8; 32]; 11], [u64; 3]);
#[derive(Serialize, Deserialize)]
struct RowWire(String, [u64; 2], [[u8; 32]; 3], [i64; 2]);
#[derive(Serialize, Deserialize)]
struct MaterialWire(
    String,
    RequestWire,
    SourceWire,
    Vec<u8>,
    [[u8; 32]; 2],
    [u64; 3],
    [i64; 4],
    [u32; 2],
    Vec<RowWire>,
);
const DOMAIN: &str = "hepta.scalar-credit.material.v1";

pub(crate) fn encode_material(m: &Material) -> Result<Vec<u8>, E> {
    m.validate()?;
    let s = &m.source;
    let c = m.contract;
    request_wire::encode(&MaterialWire(
        DOMAIN.into(),
        RequestWire::from_request(&m.request),
        SourceWire(
            [
                s.bundle_digest,
                s.bundle_owner_head,
                s.scope_digest,
                s.declared_cell_source_frontier,
                s.source_manifest_digest,
                s.source_payload_digest,
                s.source_head_digest,
                s.encoder_digest,
                s.registry_receipt.binding,
                s.registry_receipt.head_digest,
                s.registry_receipt.file_digest,
            ]
            .map(Digest32::into_array),
            [
                s.generation.get(),
                u64::try_from(s.registry_receipt.records).map_err(|_| E::CapacityExceeded)?,
                u64::try_from(s.registry_receipt.encoded_bytes).map_err(|_| E::CapacityExceeded)?,
            ],
        ),
        m.payload.clone(),
        [
            c.owner_scope_digest.into_array(),
            c.model_digest.into_array(),
        ],
        [c.generation, c.cutoff_sequence, c.maximum_feedback_lag],
        [
            c.decay_q24,
            c.trust_region.learning_rate_q24,
            c.trust_region.maximum_group_delta_q24,
            c.trust_region.maximum_global_l1_q24,
        ],
        [
            u32::try_from(m.parameter.action).map_err(|_| E::InvalidInput)?,
            u32::try_from(m.parameter.feature).map_err(|_| E::InvalidInput)?,
        ],
        m.rows
            .iter()
            .map(|r| {
                RowWire(
                    r.action_id.to_string(),
                    [r.action_sequence, r.available_sequence],
                    [
                        r.source_receipt_digest,
                        r.checkpoint_digest,
                        r.feedback_receipt_digest,
                    ]
                    .map(Digest32::into_array),
                    [r.eligibility_q24, r.modulator_q24],
                )
            })
            .collect(),
    ))
}

pub(crate) fn decode_material(bytes: &[u8]) -> Result<Material, E> {
    let MaterialWire(
        domain,
        request,
        SourceWire(hashes, numbers),
        payload,
        ch,
        cn,
        cv,
        coordinate,
        rows,
    ) = request_wire::decode(bytes)?;
    if domain != DOMAIN || payload.len() > 16_384 || !(1..=64).contains(&rows.len()) {
        return Err(E::InvalidInput);
    }
    let [
        bundle,
        owner,
        scope,
        frontier,
        manifest,
        pin,
        head,
        encoder,
        binding,
        registry,
        file,
    ] = hashes.map(Digest32::from_array);
    let [generation_value, records, encoded_bytes] = numbers;
    let [scope_digest, model_digest] = ch.map(Digest32::from_array);
    let [contract_generation, cutoff_sequence, maximum_feedback_lag] = cn;
    let [
        decay_q24,
        learning_rate_q24,
        maximum_group_delta_q24,
        maximum_global_l1_q24,
    ] = cv;
    let material = Material {
        request: request.into_request()?,
        source: AdmittedHeadSourceReceiptV1 {
            bundle_digest: bundle,
            bundle_owner_head: owner,
            scope_digest: scope,
            declared_cell_source_frontier: frontier,
            source_manifest_digest: manifest,
            source_payload_digest: pin,
            source_head_digest: head,
            encoder_digest: encoder,
            generation: generation(generation_value)?,
            registry_receipt: RegistrySnapshotReceipt {
                binding,
                head_digest: registry,
                file_digest: file,
                records: usize::try_from(records).map_err(|_| E::CapacityExceeded)?,
                encoded_bytes: usize::try_from(encoded_bytes).map_err(|_| E::CapacityExceeded)?,
            },
            authority: AuthorityPosture::DENY_ALL,
        },
        payload,
        contract: TemporalCreditContractV1 {
            owner_scope_digest: scope_digest,
            model_digest,
            generation: contract_generation,
            cutoff_sequence,
            maximum_feedback_lag,
            decay_q24,
            trust_region: PlasticityTrustRegionV1 {
                learning_rate_q24,
                maximum_group_delta_q24,
                maximum_global_l1_q24,
            },
        },
        parameter: ActionWeightV1 {
            action: usize::try_from(coordinate[0]).map_err(|_| E::InvalidInput)?,
            feature: usize::try_from(coordinate[1]).map_err(|_| E::InvalidInput)?,
        },
        rows: rows
            .into_iter()
            .map(
                |RowWire(
                    action,
                    [action_sequence, available_sequence],
                    hashes,
                    [eligibility_q24, modulator_q24],
                )| {
                    let [
                        source_receipt_digest,
                        checkpoint_digest,
                        feedback_receipt_digest,
                    ] = hashes.map(Digest32::from_array);
                    Ok(ScalarCreditRowV1 {
                        action_id: id(action)?,
                        action_sequence,
                        available_sequence,
                        source_receipt_digest,
                        checkpoint_digest,
                        feedback_receipt_digest,
                        eligibility_q24,
                        modulator_q24,
                    })
                },
            )
            .collect::<Result<_, E>>()?,
    };
    material.validate()?;
    if encode_material(&material)? != bytes {
        return Err(E::InvalidInput);
    }
    Ok(material)
}
