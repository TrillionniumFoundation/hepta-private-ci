//! Canonical registry and head-witness encodings.

use super::*;

pub(crate) fn encode_head_witness(
    witness: &RegistryHeadWitnessV1,
    binding: Digest32,
) -> Result<Vec<u8>, ArtifactStorageError> {
    if binding.is_zero() {
        return Err(ArtifactStorageError::InvalidBinding);
    }
    let text = format!(
        "{HEAD_MAGIC}\n{binding}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n",
        witness.registry_id,
        witness.generation.get(),
        witness.head_digest,
        witness.predecessor_head_digest,
        witness.authority_epoch,
        witness.signer_id,
        witness.signing_key_digest,
        witness.issued_at,
        witness.expires_at,
    );
    let bytes = text.into_bytes();
    if bytes.len() > MAX_HEAD {
        return Err(ArtifactStorageError::Capacity);
    }
    Ok(bytes)
}

pub(super) fn decode_head_witness(
    bytes: &[u8],
    expected_binding: Digest32,
) -> Result<RegistryHeadWitnessV1, ArtifactStorageError> {
    let text = std::str::from_utf8(bytes).map_err(|_| ArtifactStorageError::Corrupt)?;
    let fields: Vec<_> = text.lines().collect();
    if fields.len() != 11 || fields[0] != HEAD_MAGIC || fields[1] != expected_binding.to_string() {
        return Err(ArtifactStorageError::Corrupt);
    }
    let parse_digest =
        |value: &str| Digest32::from_str(value).map_err(|_| ArtifactStorageError::Corrupt);
    let parse_id =
        |value: &str| StableId::new(value.to_owned()).map_err(|_| ArtifactStorageError::Corrupt);
    let parse_u64 = |value: &str| {
        value
            .parse::<u64>()
            .map_err(|_| ArtifactStorageError::Corrupt)
    };
    Ok(RegistryHeadWitnessV1 {
        registry_id: parse_id(fields[2])?,
        generation: Generation::new(parse_u64(fields[3])?)
            .map_err(|_| ArtifactStorageError::Corrupt)?,
        head_digest: parse_digest(fields[4])?,
        predecessor_head_digest: parse_digest(fields[5])?,
        authority_epoch: parse_u64(fields[6])?,
        signer_id: parse_id(fields[7])?,
        signing_key_digest: parse_digest(fields[8])?,
        issued_at: parse_u64(fields[9])?,
        expires_at: parse_u64(fields[10])?,
    })
}

pub(crate) fn encode_snapshot(
    registry: &ArtifactRegistry,
    binding: Digest32,
) -> Result<Vec<u8>, ArtifactStorageError> {
    let count = registry.records().len();
    if count > MAX_DURABLE_ARTIFACT_RECORDS {
        return Err(ArtifactStorageError::Capacity);
    }
    let mut text = format!("{MAGIC}\n{binding}\n{count}\n");
    for record in registry.records() {
        match &record.event {
            ArtifactEvent::Register {
                event_id,
                manifest: m,
            } => {
                let predecessor = m.predecessor_id.as_ref().map_or("", StableId::as_str);
                text.push_str(&format!(
                    "R|{event_id}|{}|{}|{}|{predecessor}|{}|{}|{}|{}|{}|{}\n",
                    m.artifact_id,
                    m.kind.tag(),
                    m.generation.get(),
                    m.content_digest,
                    m.objective_digest,
                    m.support_digest,
                    m.producer_id,
                    m.compatibility_digest,
                    m.encoded_size_bytes,
                ));
            }
            ArtifactEvent::Quarantine(change) | ArtifactEvent::Revoke(change) => {
                let tag = match &record.event {
                    ArtifactEvent::Quarantine(_) => "Q",
                    ArtifactEvent::Revoke(_) => "V",
                    ArtifactEvent::Register { .. } => return Err(ArtifactStorageError::Semantic),
                };
                text.push_str(&format!(
                    "{tag}|{}|{}|{}|{}\n",
                    change.event_id, change.artifact_id, change.evaluator_id, change.reason_digest
                ));
            }
        }
    }
    if text.len() > MAX_SNAPSHOT {
        return Err(ArtifactStorageError::Capacity);
    }
    Ok(text.into_bytes())
}

pub(super) fn decode_event(line: &str) -> Result<ArtifactEvent, ArtifactStorageError> {
    let fields: Vec<&str> = line.split('|').collect();
    let id = |s: &str| StableId::new(s).map_err(|_| ArtifactStorageError::Corrupt);
    let digest = |s: &str| {
        s.parse::<Digest32>()
            .map_err(|_| ArtifactStorageError::Corrupt)
    };
    let number = |s: &str| s.parse::<u64>().map_err(|_| ArtifactStorageError::Corrupt);
    match fields.as_slice() {
        [
            "R",
            event,
            artifact,
            kind,
            generation,
            predecessor,
            content,
            objective,
            support,
            producer,
            compatibility,
            size,
        ] => {
            let kind = match *kind {
                "0" => ArtifactKind::Prompt,
                "1" => ArtifactKind::Policy,
                "2" => ArtifactKind::Model,
                "3" => ArtifactKind::Workflow,
                "4" => ArtifactKind::Skill,
                "5" => ArtifactKind::Parameters,
                "6" => ArtifactKind::Topology,
                "7" => ArtifactKind::Code,
                "8" => ArtifactKind::ExternalAdapter,
                "9" => ArtifactKind::SensorCore,
                _ => return Err(ArtifactStorageError::Corrupt),
            };
            Ok(ArtifactEvent::Register {
                event_id: id(event)?,
                manifest: ArtifactManifest {
                    artifact_id: id(artifact)?,
                    kind,
                    generation: Generation::new(number(generation)?)
                        .map_err(|_| ArtifactStorageError::Corrupt)?,
                    predecessor_id: if predecessor.is_empty() {
                        None
                    } else {
                        Some(id(predecessor)?)
                    },
                    content_digest: digest(content)?,
                    objective_digest: digest(objective)?,
                    support_digest: digest(support)?,
                    producer_id: id(producer)?,
                    compatibility_digest: digest(compatibility)?,
                    encoded_size_bytes: number(size)?,
                },
            })
        }
        [tag @ ("Q" | "V"), event, artifact, evaluator, reason] => {
            let change = StateChange {
                event_id: id(event)?,
                artifact_id: id(artifact)?,
                evaluator_id: id(evaluator)?,
                reason_digest: digest(reason)?,
            };
            Ok(if *tag == "Q" {
                ArtifactEvent::Quarantine(change)
            } else {
                ArtifactEvent::Revoke(change)
            })
        }
        _ => Err(ArtifactStorageError::Corrupt),
    }
}
