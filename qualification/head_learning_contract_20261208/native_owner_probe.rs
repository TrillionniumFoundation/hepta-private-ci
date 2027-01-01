//! Linux research caller: signed candidate publication, cold load, semantic binding.
//! Expected semantics come from the caller's separate input, never from the candidate.
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;
use serde_json::Value;

mod final_use_forward;
mod regular_json;

#[cfg(test)]
#[path = "final_use_forward_tests.rs"]
mod final_use_forward_tests;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const NOW: u64 = 20;
static ENCODER_CALLS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

fn id(text: &str) -> Result<StableId> {
    Ok(StableId::new(text)?)
}
fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn field<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    Ok(value[key]
        .as_str()
        .ok_or_else(|| format!("missing string {key}"))?)
}

fn contract(value: &Value) -> Result<HeadLearningContractV1> {
    let pins = |key| -> Result<Digest32> { Ok(field(value, key)?.parse()?) };
    Ok(HeadLearningContractV1 {
        encoder_digest: pins("encoder_digest")?,
        feature_schema_digest: pins("feature_schema_digest")?,
        normalization_digest: pins("normalization_digest")?,
        target_units_digest: pins("target_units_digest")?,
        objective_digest: pins("objective_digest")?,
        prior_digest: pins("prior_digest")?,
        generation: Generation::new(value["generation"].as_u64().ok_or("generation")?)?,
        feature_width: usize::try_from(value["feature_width"].as_u64().ok_or("width")?)?,
        action_ids: serde_json::from_value::<Vec<String>>(value["action_ids"].clone())?
            .into_iter()
            .map(StableId::new)
            .collect::<std::result::Result<_, _>>()?,
    })
}

fn numerical_head(value: &Value) -> Result<CellHeadV1> {
    let cell = id(field(value, "cell_id")?)?;
    let generation = Generation::new(value["generation"].as_u64().ok_or("generation")?)?;
    let encoder = field(value, "encoder_digest")?.parse()?;
    let width = usize::try_from(value["input_width"].as_u64().ok_or("input width")?)?;
    let actions = usize::try_from(value["action_width"].as_u64().ok_or("action width")?)?;
    let weights: Vec<i64> = serde_json::from_value(value["weights_q24"].clone())?;
    let bias: Vec<i64> = serde_json::from_value(value["bias_q24"].clone())?;
    let threshold = value["abstain_threshold_q24"].as_i64().ok_or("threshold")?;
    let pin = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias, threshold,
    );
    Ok(CellHeadV1::new(
        cell, generation, encoder, pin, width, actions, weights, bias, threshold,
    )?)
}

/// Real consumer: verify the externally expected contract before accepting bytes.
fn load_contract_head(
    expected: &HeadLearningContractV1,
    selected: &PinnedCandidateSpec,
    snapshot: &Path,
    payload: &Path,
    expected_cell: &StableId,
) -> Result<CellHeadV1> {
    if selected.manifest.compatibility_digest != expected.digest()? {
        return Err("expected learning contract differs from selected compatibility pin".into());
    }
    let loaded = load_pinned_candidate(
        File::open(snapshot)?,
        File::open(payload)?,
        selected.clone(),
    )?;
    let envelope: Value = serde_json::from_slice(loaded.bytes())?;
    if field(&envelope, "profile")? != "hepta.research.head-envelope.v1"
        || field(&envelope, "contract_digest")? != expected.digest()?.to_string()
    {
        return Err("candidate envelope semantic pin mismatch".into());
    }
    let head = numerical_head(&envelope["head"])?;
    expected.require_head(&head)?;
    if head.cell_id() != expected_cell
        || field(&envelope["head"], "head_digest")? != head.head_digest().to_string()
    {
        return Err("candidate head identity mismatch".into());
    }
    Ok(head)
}

fn owner_context(root: &Path, key: &SigningKey) -> Result<LearningArtifactOwnerServiceConfigV1> {
    let scope = DatasetWithdrawalScopeV1 {
        authority_domain_id: id("research:a892:authority")?,
        registry_id: id("research:a892:withdrawals")?,
        scope_id: id("research:a892:scope")?,
    };
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("research:a892:signer")?,
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 1000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("research:a892:artifacts")?,
        withdrawal_scope_digest: scope.digest(),
        minimum_registry_generation: Generation::new(1)?,
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("research:a892:lease")?,
        producer_id: id("research:a892:producer")?,
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope.digest(),
        signer_id: id("research:a892:signer")?,
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: 1,
        expires_at: 1000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    Ok(LearningArtifactOwnerServiceConfigV1 {
        root: root.join("store"),
        trust,
        writer_lease: lease,
        required_current_head: None,
        withdrawal_registry: DatasetWithdrawalRegistry::new_scoped(scope),
        storage_binding: digest("research:a892:storage"),
        now: NOW,
    })
}

fn publication(
    root: &Path,
    input: &Value,
    expected: &HeadLearningContractV1,
    key: &SigningKey,
    config: &LearningArtifactOwnerServiceConfigV1,
) -> Result<(LearningArtifactPublishRequestV1, ArtifactManifest)> {
    let head = numerical_head(&input["head"])?;
    expected.require_head(&head)?;
    let mut head_json = input["head"].clone();
    head_json["head_digest"] = json!(head.head_digest().to_string());
    let payload = serde_json::to_vec(&json!({"profile":"hepta.research.head-envelope.v1",
        "contract_digest":expected.digest()?.to_string(), "head":head_json}))?;
    let executable_digest = Digest32::of_bytes(&fs::read(std::env::current_exe()?)?);
    let source_digest = Digest32::of_bytes(&serde_json::to_vec(input)?);
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id("research:a892:head")?,
        kind: ArtifactKind::Parameters,
        generation: expected.generation,
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![source_digest],
        lineage_digests: vec![expected.digest()?, head.head_digest(), source_digest],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload),
        encoded_size_bytes: payload.len() as u64,
        training_code_digest: executable_digest,
        runtime_tuple_digest: digest("linux-native-research-v1"),
        device_profile_digest: digest("linux-cpu"),
        objective_class_digest: digest("head-semantic-binding-qualification"),
        compatibility_digest: expected.digest()?,
        schema_profile_digest: digest("hepta.research.head-envelope.v1"),
        normalization_digest: expected.normalization_digest,
        producer_id: id("research:a892:producer")?,
        created_at: 1,
        expires_at: 1000,
    };
    let withdrawals = &config.withdrawal_registry;
    let admission = admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        manifest,
        NOW,
    )?;
    let mut registry = ArtifactRegistry::new();
    let preview = ArtifactPublicationTransactionV1::begin(
        id("research:a892:publish")?,
        admission.clone(),
        withdrawals,
        &registry,
        Digest32::ZERO,
        NOW,
    )?;
    let host = LearningArtifactOwnerHost::open(
        &root.join("preview"),
        config.trust.clone(),
        config.writer_lease.clone(),
        NOW,
    )?;
    host.stage_compatibility_registration(&preview, &mut registry, NOW)?;
    let projected = registry
        .manifest(&id("research:a892:head")?)
        .ok_or("preview manifest")?
        .clone();
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: config.trust.withdrawal_scope_digest,
        binding: config.storage_binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: config.trust.registry_id.clone(),
            generation: Generation::new(1)?,
            head_digest: registry.snapshot().head_digest,
            predecessor_head_digest: Digest32::ZERO,
            authority_epoch: 1,
            signer_id: id("research:a892:signer")?,
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: NOW,
            expires_at: 1000,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    Ok((
        LearningArtifactPublishRequestV1 {
            operation_id: id("research:a892:publish")?,
            admission,
            payload,
            signed_current_head: signed,
            expected_registry_predecessor_head: Digest32::ZERO,
            now: NOW,
        },
        projected,
    ))
}

struct ProvidedFeatures;
impl SharedEncoderDriver for ProvidedFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        ENCODER_CALLS.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn evaluate_cases(
    expected: &HeadLearningContractV1,
    head: &CellHeadV1,
    cell: &StableId,
    cases: &[Value],
) -> Result<Vec<Value>> {
    let mut encoder = SharedEncoderOwnerV1::new(
        expected.encoder_digest,
        expected.generation,
        ProvidedFeatures,
    )?;
    if cases.is_empty() || cases.len() > 256 {
        return Err("expected 1..256 cases".into());
    }
    let mut outputs = Vec::new();
    for (index, case) in cases.iter().enumerate() {
        let features: Vec<i64> = serde_json::from_value(case["features_q24"].clone())?;
        let request = SharedEncoderRequestV1 {
            request_id: id(&format!("research:a892:request:{index}"))?,
            generation: expected.generation,
            encoder_digest: expected.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&features),
            input_features_q24: features,
        };
        let batch = encoder.encode_for_cells(&request, std::slice::from_ref(cell))?;
        let output = head.evaluate(&batch)?;
        let reference: Vec<i64> =
            serde_json::from_value(case["expected_action_logits_q24"].clone())?;
        if output.action_logits_q24.as_ref() != reference.as_slice()
            || Some(output.value_q24) != case["expected_value_q24"].as_i64()
            || Some(output.uncertainty_q24) != case["expected_uncertainty_q24"].as_i64()
            || Some(output.abstain) != case["expected_abstain"].as_bool()
        {
            return Err("cold-loaded forward differs".into());
        }
        outputs.push(json!({"case":index,"action_logits_q24":output.action_logits_q24.as_ref(),
            "value_q24":output.value_q24,"uncertainty_q24":output.uncertainty_q24,"abstain":output.abstain}));
    }
    Ok(outputs)
}

fn run() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    let mode = args.get(1).ok_or("missing mode")?;
    let expected_args = match mode.as_str() {
        "prepare" | "binding" => 4,
        "resume" => 6,
        _ => return Err("unknown mode".into()),
    };
    if args.len() != expected_args {
        return Err("usage: native_owner_probe prepare|binding ROOT TRUSTED_INPUT.json; resume ROOT TRUSTED_INPUT.json TRUSTED_FINAL_USE.json SIGNED_GRANT.json".into());
    }
    let root = Path::new(&args[2]);
    let input: Value = regular_json::read_json(Path::new(&args[3]), /*maximum*/ 1_048_576)?;
    let expected = contract(&input["contract"])?;
    expected.digest()?;
    if expected.action_ids.len() < 2 {
        return Err("action-order qualification requires at least two actions".into());
    }
    let mut key_bytes = [0; 32];
    if mode == "prepare" {
        fs::create_dir(root)?;
        File::open("/dev/urandom")?.read_exact(&mut key_bytes)?;
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(root.join("synthetic-key.bin"))?;
        file.write_all(&key_bytes)?;
        file.sync_all()?;
    } else {
        File::open(root.join("synthetic-key.bin"))?.read_exact(&mut key_bytes)?;
    }
    let key = SigningKey::from_bytes(&key_bytes);
    let mut config = owner_context(root, &key)?;
    let (request, manifest) = publication(root, &input, &expected, &key, &config)?;
    if mode == "prepare" {
        let mut owner = LearningArtifactOwnerService::open(config)?;
        let receipt = owner.publish(request.clone())?;
        if receipt.authority.grants_any() || owner.publish(request)? != receipt {
            return Err("publication authority or retry mismatch".into());
        }
        println!(
            "{}",
            json!({"phase":"published", "contract_digest":expected.digest()?.to_string(),
            "payload_digest":manifest.content_digest.to_string(), "registry_head":receipt.registry_head_digest.to_string(),
            "candidate_only":true, "authority":"DENY_ALL", "pid":std::process::id()})
        );
        return Ok(());
    }
    config.required_current_head = Some(request.signed_current_head);
    let owner = LearningArtifactOwnerService::open(config)?;
    let current = owner.current_registry_view(NOW)?;
    let receipt = current.receipt();
    let snapshot = root.join("store/registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    let payload = root.join("store/payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.content_digest
    ));
    let selected = PinnedCandidateSpec {
        registry_receipt: receipt,
        manifest,
    };
    let cell = id(field(&input["head"], "cell_id")?)?;
    let head = load_contract_head(&expected, &selected, &snapshot, &payload, &cell)?;
    owner.revalidate_current_registry_view(&current, NOW)?;
    let mut rejects = Vec::new();
    for label in ["action_order", "encoder", "generation"] {
        let mut wrong = expected.clone();
        match label {
            "action_order" => wrong.action_ids.reverse(),
            "encoder" => wrong.encoder_digest = digest("different-encoder"),
            "generation" => wrong.generation = wrong.generation.next()?,
            _ => return Err("unknown mutation".into()),
        }
        match load_contract_head(&wrong, &selected, &snapshot, &payload, &cell) {
            Ok(_) => return Err(format!("unexpected acceptance: {label}").into()),
            Err(error) => rejects.push(json!({"case":label,"error":error.to_string()})),
        }
    }
    let corrupt = root.join("corrupt-copy.bin");
    let mut bytes = fs::read(&payload)?;
    let last = bytes.last_mut().ok_or("empty payload")?;
    *last ^= 1;
    fs::write(&corrupt, bytes)?;
    match load_contract_head(&expected, &selected, &snapshot, &corrupt, &cell) {
        Ok(_) => return Err("tampered payload accepted".into()),
        Err(error) => rejects.push(json!({"case":"payload_bytes","error":error.to_string()})),
    }
    let binding = final_use_forward::forward_binding(&expected, &head, &selected, &input["cases"])?;
    if mode == "binding" {
        println!(
            "{}",
            json!({"binding":binding,"forward_calls":0,"candidate_only":true})
        );
        return Ok(());
    }
    let context: final_use_forward::CompatibilityFinalUseConfig =
        regular_json::read_json(Path::new(&args[4]), /*maximum*/ 65_536)?;
    let signed = regular_json::read_json(Path::new(&args[5]), /*maximum*/ 65_536)?;
    let authority = codex_hepta_contracts::FinalUseAuthority::open_state_dir(
        &context.state_dir,
        context.signer_id,
        context.verifying_key,
        context.revocations,
    )?;
    let outputs =
        final_use_forward::with_final_use_forward(&authority, &signed, &binding, || {
            owner.revalidate_current_registry_view(&current, NOW)?;
            let outputs = evaluate_cases(
                &expected,
                &head,
                &cell,
                input["cases"].as_array().ok_or("cases")?,
            )?;
            owner.revalidate_current_registry_view(&current, NOW)?;
            Ok::<_, Box<dyn std::error::Error>>(outputs)
        })??;
    println!(
        "{}",
        json!({"phase":"cold-loaded", "head_digest":head.head_digest().to_string(),
        "compatibility_digest":selected.manifest.compatibility_digest.to_string(),"outputs":outputs,
        "rejections":rejects,"expected_contract_source":"independent caller input", "authority":"DENY_ALL",
        "candidate_only":true,"encoder_calls":ENCODER_CALLS.load(std::sync::atomic::Ordering::SeqCst),"final_use_fence":"held_through_forward_and_validation",
        "final_use_trust":"compatibility_only_no_external_rollback_oracle","pid":std::process::id()})
    );
    Ok(())
}

fn main() -> Result<()> {
    let result = run();
    if let Err(error) = &result {
        eprintln!(
            "{}",
            json!({"phase":"failed","error":error.to_string(),
            "encoder_calls":ENCODER_CALLS.load(std::sync::atomic::Ordering::SeqCst)})
        );
    }
    result
}
