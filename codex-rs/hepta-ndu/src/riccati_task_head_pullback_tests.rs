use super::checked;
use super::control;
use super::five_menu;
use crate::EpisodeRiccatiGraphV1;
use crate::EpisodeWorkAccountV1;
use crate::RiccatiTaskHeadPullbackErrorV1 as Error;
use crate::RiccatiTaskHeadPullbackProgressV1 as Progress;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_neuron::LoadedTaskHeadV1;
use codex_hepta_neuron::TASK_HEAD_PULLBACK_METADATA_UNITS_V1;
use codex_hepta_neuron::TaskHeadPullbackErrorV1 as NumericError;
use codex_hepta_neuron::TaskHeadPullbackIntervalV1 as Interval;
use codex_hepta_neuron::TaskHeadPullbackSeedV1 as Seed;
use codex_hepta_neuron::task_head_pullback_feature_digest_v1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

fn complete() -> (EpisodeWorkAccountV1, EpisodeRiccatiGraphV1) {
    let (model, graph) = five_menu();
    let account = EpisodeWorkAccountV1::new(control());
    let mut owner = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(owner.solve(&model, &graph));
    (account, owner)
}
fn head() -> LoadedTaskHeadV1 {
    let mut weights = [0.0_f32; 29];
    weights[5] = 7.0;
    weights[7] = 10.0;
    weights[12] = 0.25;
    weights[17] = 1.0;
    let bytes: Vec<u8> = weights
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect();
    // The NDU crate has no serde_json dependency. This fixed bounded fixture
    // uses the actual public artifact loader without adding any dependency.
    let digest = Digest32::of_bytes(b"declared-source");
    let manifest = format!(
        r#"{{"schema":"hepta.native-task-head.v1","numeric_profile":"f32-io-f64-accum-gelu-erf-v1",
"state_contract":"zero_state_only","mode":"SHADOW_ONLY","authority":"DENY_ALL",
"feature_layout":"concat-text-image-product-absolute-difference-cosine-v1",
"feature_identity":{{"encoder_sha256":"{digest}","checkpoint_revision":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
"preprocess_sha256":"{digest}","generation":1,"scope_id":"pullback-test","purpose":"research","revocation_epoch":0}},
"width":5,"state_width":1,"adapter_rank":1,"task_count":2,"required_present_mask":3,
"temperature":1.0,"confidence_threshold":0.75,"source_head_manifest_sha256":"{digest}",
"source_head_weights_sha256":"{digest}","weights_sha256":"{}","weights_bytes":{}}}"#,
        Digest32::of_bytes(&bytes),
        bytes.len(),
    );
    checked(LoadedTaskHeadV1::from_artifact(
        manifest.as_bytes(),
        &bytes,
        Digest32::of_bytes(manifest.as_bytes()),
    ))
}
fn seed(head: &LoadedTaskHeadV1, input: &[f32]) -> Seed {
    let one = checked(Interval::point(1.0));
    let zero = Interval::zero();
    Seed {
        manifest_sha256: head.manifest_sha256(),
        feature_words_digest: checked(task_head_pullback_feature_digest_v1(input, 3)),
        present_mask: 3,
        logits: vec![one, zero],
        probabilities: vec![zero; 2],
    }
}

#[test]
fn actual_native_head_pullback_keeps_primal_and_charges_the_same_private_account() {
    let head = head();
    let input = [1.0, 0.0, 0.0, 0.0, 0.0];
    let request = seed(&head, &input);
    let (account, mut owner) = complete();
    let before = account.snapshot();
    let primal = owner.solution().cloned();
    let native = checked(head.predict(&input, head.feature_identity(), 3));
    let mut out = Progress::default();
    checked(owner.continuous_native_task_head_pullback(
        &head,
        &input,
        head.feature_identity(),
        3,
        &request,
        &mut out,
    ));
    assert!(out.completed() && out.numeric_progress().completed());
    assert_eq!(out.graph_digest(), owner.progress().graph_digest());
    assert_eq!(out.numeric_progress().native_prediction(), Some(&native));
    assert_eq!(owner.solution().cloned(), primal);
    assert_eq!(account.snapshot().issued_counters, before.issued_counters);
    let expected =
        1 + TASK_HEAD_PULLBACK_METADATA_UNITS_V1 + head.continuous_pullback_vector_units_v1();
    assert_eq!(out.charged_work_units(), expected);
    assert_eq!(
        account.snapshot().spent_units - before.spent_units,
        expected
    );
    assert!(account.snapshot().spent_units < 200_000_000);
    let gradient = out.numeric_progress().parameter_cotangents()[6];
    assert!(gradient.lower <= 5.0 / 8.0 && 5.0 / 8.0 <= gradient.upper);
    let spent = account.snapshot().spent_units;
    assert_eq!(
        owner.continuous_native_task_head_pullback(
            &head,
            &input,
            head.feature_identity(),
            3,
            &request,
            &mut out
        ),
        Err(Error::ReusedAttempt)
    );
    assert_eq!(account.snapshot().spent_units, spent);
}

#[test]
fn binding_failure_retains_prepaid_work_and_cannot_be_retried_on_that_episode() {
    let head = head();
    let input = [1.0, 0.0, 0.0, 0.0, 0.0];
    let mut request = seed(&head, &input);
    request.manifest_sha256 = Digest32::of_bytes(b"wrong-manifest");
    let (account, mut owner) = complete();
    let before = account.snapshot().spent_units;
    let mut out = Progress::default();
    assert_eq!(
        owner.continuous_native_task_head_pullback(
            &head,
            &input,
            head.feature_identity(),
            3,
            &request,
            &mut out
        ),
        Err(Error::Numeric(NumericError::Binding))
    );
    assert_eq!(
        out.first_error(),
        Some(Error::Numeric(NumericError::Binding))
    );
    assert!(!out.completed());
    assert!(out.numeric_progress().native_prediction().is_none());
    assert!(out.numeric_progress().parameter_cotangents().is_empty());
    assert_eq!(
        account.snapshot().spent_units - before,
        out.charged_work_units()
    );
    assert!(out.charged_work_units() > TASK_HEAD_PULLBACK_METADATA_UNITS_V1);
    assert!(account.snapshot().first_failure.is_some());
    let mut later = Progress::default();
    assert!(matches!(
        owner.continuous_native_task_head_pullback(
            &head,
            &input,
            head.feature_identity(),
            3,
            &seed(&head, &input),
            &mut later
        ),
        Err(Error::Work(_))
    ));
    assert_eq!(later.charged_work_units(), 0);
    assert!(!later.numeric_progress().started());
}

#[test]
fn incomplete_cancelled_and_small_accounts_reject_before_numeric_read_or_allocation() {
    let head = head();
    let input = [1.0, 0.0, 0.0, 0.0, 0.0];
    let request = seed(&head, &input);
    let account = EpisodeWorkAccountV1::new(control());
    let mut incomplete = checked(EpisodeRiccatiGraphV1::new(&account));
    let mut out = Progress::default();
    assert_eq!(
        incomplete.continuous_native_task_head_pullback(
            &head,
            &input,
            head.feature_identity(),
            3,
            &request,
            &mut out
        ),
        Err(Error::IncompleteGraph)
    );
    assert_eq!(out.charged_work_units(), 1);
    assert!(!out.numeric_progress().started());

    let (limits, cancellation) = checked(WorkControlV1::new(10_000, 200_000_000));
    let account = EpisodeWorkAccountV1::new(limits);
    let (model, graph) = five_menu();
    let mut owner = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(owner.solve(&model, &graph));
    cancellation.cancel();
    let mut out = Progress::default();
    assert!(matches!(
        owner.continuous_native_task_head_pullback(
            &head,
            &input,
            head.feature_identity(),
            3,
            &request,
            &mut out
        ),
        Err(Error::Work(_))
    ));
    assert_eq!(out.charged_work_units(), 0);
    assert!(!out.numeric_progress().started());

    // A separately declared bounded account forces vector precharge to fail.
    // It is a negative fixture, not an alternate account used by one pullback.
    let (baseline, _owner) = complete();
    let prefix = baseline.snapshot().spent_units;
    let cap = prefix + 1 + TASK_HEAD_PULLBACK_METADATA_UNITS_V1;
    assert!(cap < 200_000_000);
    let limits = checked(WorkControlV1::new(10_000, cap)).0;
    let account = EpisodeWorkAccountV1::new(limits);
    let mut limited = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(limited.solve(&model, &graph));
    assert_eq!(account.snapshot().spent_units, prefix);
    let mut out = Progress::default();
    assert!(matches!(
        limited.continuous_native_task_head_pullback(
            &head,
            &input,
            head.feature_identity(),
            3,
            &request,
            &mut out
        ),
        Err(Error::Work(_))
    ));
    assert_eq!(
        out.charged_work_units(),
        1 + TASK_HEAD_PULLBACK_METADATA_UNITS_V1
    );
    assert_eq!(
        account.snapshot().first_rejected_units,
        Some(head.continuous_pullback_vector_units_v1())
    );
    assert!(out.graph_digest().is_none());
    assert!(!out.numeric_progress().started());
}
