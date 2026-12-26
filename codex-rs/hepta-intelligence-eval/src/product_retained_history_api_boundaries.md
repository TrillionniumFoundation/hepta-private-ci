# Current APIs and original archive types

Original archive reads keep separate types. They do not provide a current
cohort plan, retained computation handle, signed execution, or qualification.
Each current API example compiles without running a provider or a write. Its
paired rejection changes only the indicated parameter type to the historical
type. Current implementations and their runtime checks are unchanged.

## V1 input start

Current parameter:

```no_run
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1, P: FinalHoldoutProviderV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut RetainedProductEvaluationInputsV1<A>,
    provider: &mut P,
) {
    let _ = runner.start_retained_temporal_comparison(
        plan, candidate, baseline, retained, provider,
    );
}
```

Historical parameter is refused by the same API:

```compile_fail,E0308
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1, P: FinalHoldoutProviderV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut HistoricalProductEvaluationInputsV1,
    provider: &mut P,
) {
    let _ = runner.start_retained_temporal_comparison(
        plan, candidate, baseline, retained, provider,
    );
}
```

## V1 input recomputation

Current parameter:

```no_run
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut RetainedProductEvaluationInputsV1<A>,
) {
    let _ = runner.recompute_retained_temporal_comparison(
        plan, candidate, baseline, retained,
    );
}
```

Historical parameter is refused by the same API:

```compile_fail,E0308
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut HistoricalProductEvaluationInputsV1,
) {
    let _ = runner.recompute_retained_temporal_comparison(
        plan, candidate, baseline, retained,
    );
}
```

## V2 result start

Current parameter:

```no_run
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1, P: FinalHoldoutProviderV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut RetainedProductEvaluationV2<A>,
    provider: &mut P,
) {
    let _ = runner.start_retained_temporal_comparison_v2(
        plan, candidate, baseline, retained, provider,
    );
}
```

Historical parameter is refused by the same API:

```compile_fail,E0308
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1, P: FinalHoldoutProviderV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut HistoricalProductEvaluationV2<A>,
    provider: &mut P,
) {
    let _ = runner.start_retained_temporal_comparison_v2(
        plan, candidate, baseline, retained, provider,
    );
}
```

## V2 result recomputation

Current parameter:

```no_run
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut RetainedProductEvaluationV2<A>,
) {
    let _ = runner.recompute_retained_temporal_comparison_v2(
        plan, candidate, baseline, retained,
    );
}
```

Historical parameter is refused by the same API:

```compile_fail,E0308
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut HistoricalProductEvaluationV2<A>,
) {
    let _ = runner.recompute_retained_temporal_comparison_v2(
        plan, candidate, baseline, retained,
    );
}
```

## Current qualification bundle

Current parameter:

```no_run
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1>(
    runner: &ProductEvaluationRunnerV1<S>,
    temporal: &ProductTemporalEvaluationReceiptV1,
    context: &ProductQualificationContextV1,
) {
    let _ = runner.qualification_bundle(temporal, context);
}
```

Historical parameter is refused by the same API:

```compile_fail,E0308
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1>(
    runner: &ProductEvaluationRunnerV1<S>,
    temporal: &HistoricalProductTemporalReceiptV1,
    context: &ProductQualificationContextV1,
) {
    let _ = runner.qualification_bundle(temporal, context);
}
```

## Current qualification publication

Current parameter:

```no_run
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
fn boundary<S: FinalHoldoutCasStoreV1>(
    runner: &ProductEvaluationRunnerV1<S>,
    temporal: &ProductTemporalEvaluationReceiptV1,
    context: &ProductQualificationContextV1,
    evidence: &SignedEvaluationEvidenceV1,
    timing: ProductTimingEvidenceV1<'_>,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
    sink: &mut dyn ProductQualificationEvidenceSinkV1,
) {
    let _ = runner.qualify_and_persist(
        temporal, context, evidence, timing, verifier, now, sink,
    );
}
```

Historical parameter is refused by the same API:

```compile_fail,E0308
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
fn boundary<S: FinalHoldoutCasStoreV1>(
    runner: &ProductEvaluationRunnerV1<S>,
    temporal: &HistoricalProductTemporalReceiptV1,
    context: &ProductQualificationContextV1,
    evidence: &SignedEvaluationEvidenceV1,
    timing: ProductTimingEvidenceV1<'_>,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
    sink: &mut dyn ProductQualificationEvidenceSinkV1,
) {
    let _ = runner.qualify_and_persist(
        temporal, context, evidence, timing, verifier, now, sink,
    );
}
```

## Current signed qualification revalidation

Current parameter:

```no_run
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
fn boundary(
    receipt: &ProductQualificationReceiptV1,
    bundle: IndependentEvaluationBundleV1,
    roles: Vec<MetricRoleContractV2>,
    evidence: &SignedEvaluationEvidenceV1,
    timing: ProductTimingEvidenceV1<'_>,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) {
    let _ = revalidate_product_qualification_v1(
        receipt, bundle, roles, evidence, timing, verifier, now,
    );
}
```

Historical parameter is refused by the same API:

```compile_fail,E0308
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
fn boundary(
    receipt: &HistoricalProductQualificationReceiptV1,
    bundle: IndependentEvaluationBundleV1,
    roles: Vec<MetricRoleContractV2>,
    evidence: &SignedEvaluationEvidenceV1,
    timing: ProductTimingEvidenceV1<'_>,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) {
    let _ = revalidate_product_qualification_v1(
        receipt, bundle, roles, evidence, timing, verifier, now,
    );
}
```

## Current retained qualification source, creation, publication and revalidation

Current parameter:

```no_run
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1, B: HoldoutAnchorAuthorityV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut RetainedProductEvaluationV2<A>,
    storage: ProductInputRetentionStorageV1<B>,
    operation: ProductQualificationOperationV1,
    policy: ProductQualificationPublicationPolicyV1,
    request: ProductQualificationPublicationRequestV1<'_>,
    current_use: ProductQualificationCurrentUseV1<'_>,
) -> Result<(), ProductInputRetentionErrorV1> {
    let mut source = ProductQualificationSourceV1 {
        product_plan: plan,
        candidate_plan: candidate,
        baseline_plan: baseline,
        retained_evaluation: retained,
    };
    let mut publication = runner.create_retained_qualification_v1(
        &mut source, storage, operation, policy,
    )?;
    let _ = runner.publish_retained_qualification_v1(
        &mut source, &mut publication, request,
    )?;
    let _ = runner.revalidate_retained_qualification_v1(
        &mut source, &mut publication, current_use,
    )?;
    Ok(())
}
```

Historical parameter is refused by the same API:

```compile_fail,E0308
use codex_hepta_intelligence_eval::*;
fn boundary<S: FinalHoldoutCasStoreV1, A: HoldoutAnchorAuthorityV1, B: HoldoutAnchorAuthorityV1>(
    runner: &mut ProductEvaluationRunnerV1<S>,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut HistoricalProductEvaluationV2<A>,
    storage: ProductInputRetentionStorageV1<B>,
    operation: ProductQualificationOperationV1,
    policy: ProductQualificationPublicationPolicyV1,
    request: ProductQualificationPublicationRequestV1<'_>,
    current_use: ProductQualificationCurrentUseV1<'_>,
) -> Result<(), ProductInputRetentionErrorV1> {
    let mut source = ProductQualificationSourceV1 {
        product_plan: plan,
        candidate_plan: candidate,
        baseline_plan: baseline,
        retained_evaluation: retained,
    };
    let mut publication = runner.create_retained_qualification_v1(
        &mut source, storage, operation, policy,
    )?;
    let _ = runner.publish_retained_qualification_v1(
        &mut source, &mut publication, request,
    )?;
    let _ = runner.revalidate_retained_qualification_v1(
        &mut source, &mut publication, current_use,
    )?;
    Ok(())
}
```
