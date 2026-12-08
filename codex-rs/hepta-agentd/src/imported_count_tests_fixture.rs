//! Actual old documents enter a new isolated native research owner exactly once.
//! No original solve call is repeated and no historical native custody is claimed.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::ExternalFiniteObservationPinsV1;
use crate::ExternalFiniteObservationV1;
use std::collections::BTreeMap;

pub(super) struct CountFixture {
    pub realm: realm::CountRealm,
    pub dataset: ImportedObservationDatasetV1,
    pub order: Vec<String>,
    pub uses: Vec<SharedExperienceUseV1>,
    pub identity: Value,
    pub config: EventMemoryProcessConfigV1,
}

pub(super) fn update_budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 4 * 1024 * 1024,
        maximum_elapsed_micros: 30_000_000,
    }
}

impl CountFixture {
    pub(super) async fn create(root: &Path) -> ImportResult<Self> {
        let originals = PathBuf::from(std::env::var("HEPTA_EVENT_DEV_ORIGINALS")?);
        let identity_bytes = std::fs::read(std::env::var("HEPTA_COUNT_CHILD_IDENTITY")?)?;
        if Digest32::of_bytes(&identity_bytes).to_string()
            != "fcb8ca3dca50008c5368121191b38e1bf7d54c1a66f5f1cc0388c1148b58a9ba"
        {
            return Err("complete original 127-source child identity required".into());
        }
        let identity: Value = serde_json::from_slice(&identity_bytes)?;
        let config_bytes = std::fs::read(std::env::var("HEPTA_EVENT_MEMORY_SOURCE_CONFIG")?)?;
        if Digest32::of_bytes(&config_bytes).to_string()
            != "d9d6db4f1b6cf8ef0b271d12b628b99360737da290ed3c8b9f2f48f345d131b3"
        {
            return Err("complete original private-source host configuration required".into());
        }
        let cfg = crate::source_memory_raw::RawObject::parse(&config_bytes)?;
        cfg.fields("schema python python_sha256 project_root source_pins runtime_sha256 maximum_elapsed_seconds")?;
        if cfg.text("schema")? != "hepta.event-memory-host-config.v1" {
            return Err("source configuration profile differs".into());
        }
        let pins: BTreeMap<PathBuf, String> = serde_json::from_str(cfg.raw("source_pins")?)?;
        let config = EventMemoryProcessConfigV1 {
            python: cfg.text("python")?.into(),
            python_sha256: cfg.digest("python_sha256")?,
            project_root: cfg.text("project_root")?.into(),
            source_pins: pins
                .into_iter()
                .map(|(p, s)| Ok((p, s.parse()?)))
                .collect::<ImportResult<_>>()?,
            runtime_sha256: cfg.digest("runtime_sha256")?,
            maximum_elapsed: std::time::Duration::from_secs(cfg.count("maximum_elapsed_seconds")?),
        };
        let scope = imported_count_parameter_scope_v1(&identity, ImportedCountModeV1::Identity)?;
        let realm = realm::CountRealm::create(root, &scope).await?;
        let index_bytes = std::fs::read(
            originals
                .parent()
                .ok_or("original index parent")?
                .join("READONLY-INDEX.json"),
        )?;
        if Digest32::of_bytes(&index_bytes).to_string()
            != "b61379b59eb6ee6f9a1142a121b62a457ed2bc8be4aebc4317e4f47a0bd66d1c"
        {
            return Err("complete independently recorded original file index required".into());
        }
        let index: Value = serde_json::from_slice(&index_bytes)?;
        let read = |name: &str| -> ImportResult<(Vec<u8>, Digest32)> {
            let bytes = std::fs::read(originals.join(name))?;
            let pin: Digest32 = index["originals"][name]["sha256"]
                .as_str()
                .ok_or("exact original pin missing")?
                .parse()?;
            if Digest32::of_bytes(&bytes) != pin {
                return Err("original external document changed".into());
            }
            Ok((bytes, pin))
        };
        let (plan, plan_pin) = read("PLAN.json")?;
        let mut inputs = Vec::new();
        for name in ["R_A1", "M_A1", "M_A2", "M_B1", "M_C1"] {
            let (a, ap) = read(&format!("{name}-ATTEMPT.json"))?;
            let (e, ep) = read(&format!("{name}-EXECUTION.json"))?;
            let (o, op) = read(&format!("{name}-OBSERVATION.json"))?;
            inputs.push((
                name,
                ImportedExternalSourceV1::observation(
                    &ExternalFiniteObservationV1::from_original_bytes(
                        &plan,
                        &a,
                        &e,
                        &o,
                        ExternalFiniteObservationPinsV1 {
                            plan: plan_pin,
                            attempt: ap,
                            execution: ep,
                            observation: op,
                        },
                    )?,
                )?,
            ));
        }
        let (withdrawal, pin) = read("M_A1-WITHDRAWAL.json")?;
        inputs.push((
            "M_A1-retraction",
            ImportedExternalSourceV1::retraction(&withdrawal, pin)?,
        ));
        let mut uses = Vec::new();
        let mut order = Vec::new();
        for (name, source) in inputs {
            let prepared = realm
                .source
                .prepare(
                    StableId::new(format!("count-update-import:{name}"))?,
                    source,
                )
                .await?;
            let signed =
                realm.sign(LearningEvidenceRoleV1::Observer, prepared.signing_payload())?;
            let receipt = realm
                .source
                .import(
                    prepared,
                    signed,
                    &realm.root.join("independent-control/imports").join(name),
                )
                .await?;
            receipt.journal_postcheck?;
            receipt.source_postcheck?;
            order.push(receipt.memory.id.memory_id.as_str().to_owned());
            uses.push(
                realm
                    .memory
                    .grant_shared_experience(
                        &realm.access,
                        &SharedExperienceGrantV1 {
                            memory_id: receipt.memory.id.memory_id,
                            memory_revision: receipt.memory.id.revision,
                            consumer: realm.consumer.clone(),
                            purpose: realm.purpose.clone(),
                            expires_at_unix_seconds: (realm.clock.now_unix_ms()? / 1000) as i64
                                + 240,
                        },
                        0,
                    )
                    .await?,
            );
        }
        let proposal = realm
            .source
            .preview_dataset(
                StableId::new("count-update-imported-dataset")?,
                realm.consumer.clone(),
                realm.purpose.clone(),
                uses.clone(),
                update_budget(),
            )
            .await?;
        let signed = realm.sign(
            LearningEvidenceRoleV1::Evaluator,
            proposal.signing_payload(),
        )?;
        let dataset = realm
            .source
            .admit_dataset(proposal, signed, update_budget())
            .await?;
        crate::cell_semantic_process::write_new(
            &realm.root.join("DATASET.json"),
            &dataset.original_descriptor()?,
        )?;
        File::open(&realm.root)?.sync_all()?;
        Ok(Self {
            realm,
            dataset,
            order,
            uses,
            identity,
            config,
        })
    }
}
