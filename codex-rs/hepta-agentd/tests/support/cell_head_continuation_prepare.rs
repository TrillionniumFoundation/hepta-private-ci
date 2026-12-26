//! Issue one fresh exact ModelUpdate only after the new original Memory preview.
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLease;

pub struct Prepared {
    pub training: memory::Training,
    pub model: CellHeadSourceSetModelUpdateLeaseV1,
    pub work_digest: Digest32,
}

pub async fn prepare(
    memory: &memory::Memory,
    n: &numeric::Numerical,
    learner: &CellHeadUpdateLearnerV1<'_>,
) -> TestResult<Prepared> {
    let mut request = n.request(learner)?;
    request.proposal_id = id("fresh-authorized-generation-three");
    let witness = FileAnchorWitnessStore::open(
        new_file(&memory.root.join("independent-control-domain/fit.witness"))?,
        JournalScope {
            scope_digest: d("fresh-generation-three-original-journal"),
            objective_digest: n.frozen.objective_class_digest.parse()?,
        },
        Generation::new(1)?,
        2,
    )?;
    let prepared = memory
        .memory
        .with_replay(
            &memory.consumer,
            &memory.target,
            &memory.rows,
            &memory.uses,
            memory::replay_budget(),
            |entry| {
                let mut journal = CellHeadSourceSetTrainingJournalV1::open(
                    new_file(&memory.root.join("fit.journal"))
                        .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                    witness,
                    CellHeadSourceSetTrainingOwnerBindingV1 {
                        budget: CellHeadSourceSetTrainingBudgetV1 {
                            maximum_material_bytes: 1_048_576,
                            maximum_frame_payload_bytes: 4 * 1_048_576,
                        },
                        training_owner_id: id(memory::PRODUCER),
                        attempt_id: request.proposal_id.clone(),
                        update_owner_id: id(memory::ADMIN),
                        update_authorization_id: id(memory::MODEL_LEASE),
                        sources: entry.source_grants().to_vec(),
                    },
                )?;
                let preview = journal.preview(learner, &request, &n.binding)?;
                Ok((journal, preview))
            },
        )
        .await?;
    save(
        &memory.root,
        "preview-boundary.json",
        &json!({
            "source_postcheck":format!("{:?}",prepared.source_postcheck),
            "entry_error":prepared.outcome.as_ref().err().map(ToString::to_string),
            "new_model_update_issued":false
        }),
    )?;
    let (journal, preview) = prepared.outcome?;
    prepared.source_postcheck?;
    let route = CellHeadSourceSetTrainingColdRouteV1::from_preview(&preview).to_bytes()?;
    write_new(&memory.root.join("original-route.json"), &route)?;
    let work_digest = Digest32::of_bytes(&route);
    // The real issuer is called after releasing every Memory writer.
    let now = memory.clock.now_unix_ms()?;
    memory.admin.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: memory::MODEL_LEASE.into(),
            authority_epoch: 1,
            revision: 1,
            binding: cell_head_source_set_model_update_binding_v1(&preview)?,
            issued_at_unix_ms: now,
            expires_at_unix_ms: now + 30_000,
        },
        0,
    )?;
    let model = CellHeadSourceSetModelUpdateLeaseV1::new(
        memory.admin.verifier(),
        id(memory::MODEL_LEASE),
        1,
    )?;
    save(
        &memory.root,
        "fresh-model-update-intent.json",
        &json!({
            "work_digest":work_digest.to_string(),
            "from_generation":request.from_generation.get(),
            "candidate_generation":request.candidate_generation.get(),
            "source_frontier":request.source_frontier.to_string(),
            "dataset_digest":request.dataset_digest.to_string(),
            "real_model_update_issued":true,
            "automatic_retry":false,"provider_calls":0
        }),
    )?;
    Ok(Prepared {
        training: memory::Training { journal, request },
        model,
        work_digest,
    })
}
