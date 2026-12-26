//! Fresh native batch plus actual old-parent/new-source live join.
use super::operator_action_sample::NativeActionMemoryIngressV1;
use super::operator_action_sample::NativeCalibratedDatasetV1;
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::write_value;
use super::operator_memory_training::OperatorLearningTargetV1;
use super::operator_memory_training::OperatorTrainingAttemptV1;
use super::operator_memory_training::OperatorTrainingExecutionV1;
use super::operator_memory_training::SingleUserLearningOwnersV1;
use super::operator_memory_training::prepare_native_action_dataset_v1;
use super::operator_parent_selection::OperatorParentSelectionV1;
use super::operator_parent_selection::SelectedOperatorParentV1;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_runtime_config::OperatorConfigV1;
use codex_hepta_agentd::CellHeadCurrentReplayRequestV1;
use codex_hepta_agentd::with_current_cell_head_replay_pair_v1;
use codex_hepta_memory::SharedReplayConsumerOutcomeV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingPreviewV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use serde_json::json;

pub(crate) async fn train_continued_native_action_dataset_v1(
    dataset: &NativeCalibratedDatasetV1,
    ingress: &NativeActionMemoryIngressV1,
    target: OperatorLearningTargetV1<'_>,
    owners: SingleUserLearningOwnersV1<'_>,
    attempt: OperatorTrainingAttemptV1,
    persist_original_preview: impl FnOnce(&CellHeadSourceSetTrainingPreviewV1) -> OperatorResult<()>,
    selection: &OperatorParentSelectionV1,
    config: &OperatorConfigV1,
    data: &PrivateOperatorDirectoryV1,
) -> OperatorResult<OperatorTrainingExecutionV1> {
    let declared_producer = attempt.training_owner_id.clone();
    let mut prepared = prepare_native_action_dataset_v1(
        dataset,
        ingress,
        OperatorLearningTargetV1 {
            parent: target.parent,
            binding: target.binding,
            plan: target.plan,
        },
        SingleUserLearningOwnersV1 {
            memory: owners.memory,
            access: owners.access,
            consumer: owners.consumer,
            model_admin: owners.model_admin,
            clock: owners.clock,
        },
        attempt,
        persist_original_preview,
    )
    .await?;
    let mut selected = SelectedOperatorParentV1::open(
        selection,
        &data.path().join("continued-fit-parent"),
        prepared.work_digest,
    )
    .await?;
    let result:OperatorResult<_>=async {
        selected.require_successor(config)?;
        if declared_producer.as_str()!=selected.artifact.authority.producer_id {
            return Err("fresh ModelUpdate producer differs from original actual authority".into());
        }
        let original_uses=selected.actual_uses().await?;
        let current_pin=selection.current_pin()?;
        let (old,mut parent)=selected.parts(&original_uses);
        let joined=with_current_cell_head_replay_pair_v1(owners.consumer,[
            old,CellHeadCurrentReplayRequestV1 { owner:owners.memory,target:&prepared.replay_target,
                rows:&prepared.rows,expected:&prepared.memory_uses }],
            prepared.replay_budget,
            |old,new|Ok(parent.with_parent(old,current_pin,prepared.work_digest,"formal-fit",|current| {
                if current.artifact()!=target.parent || current.binding()!=target.binding {
                    return Err(CellHeadTrainingErrorV1::ContextMismatch);
                }
                let mut authorization=new.authorization(&prepared.model);
                prepared.journal.admit(&mut prepared.learner,&prepared.request,target.binding,&mut authorization)?.run()
            }))).await?;
        write_value(data,"continued-fit-boundary.json",&json!({
            "actual_callback":format!("{:?}",joined.outcome),"memory_postcheck":format!("{:?}",joined.memory_postcheck),
            "current_postchecks":format!("{:?}",joined.current_postchecks),
            "numerical_attempt":format!("{:?}",prepared.learner.attempt_receipt()),
            "source_purposes_preserved":true,"fresh_model_update":true,"producer_from_original_authority":declared_producer.as_str()
        }))?;
        for check in joined.current_postchecks.ok_or("paired callback did not enter")? { check?; }
        let attempt=joined.outcome??;attempt.source_postcheck?;attempt.artifact_postcheck?;
        parent.artifact.check()?;
        Ok(OperatorTrainingExecutionV1 { request:prepared.request,journal:prepared.journal,memory_uses:prepared.memory_uses,
            result:SharedReplayConsumerOutcomeV1 { outcome:attempt.outcome,source_postcheck:joined.memory_postcheck } })
    }.await;
    selected.close().await;
    result
}
