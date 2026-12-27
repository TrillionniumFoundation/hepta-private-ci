//! Real FinalUse verification and both WALs; issuer/admission are test fixtures.
use super::*;

#[test]
fn scalar_reordered_and_other_budget_grants_cannot_authorize_a_bank_and_recovery_is_read_only() {
    let expiry = unix_ms().expect("clock") + 60_000;
    let source = sequence(
        identity(FeatureModalityV3::Text),
        vec![Q, 0, 0, Q],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        expiry,
    );
    let selected = bank_provider(Arc::clone(&source), &[0, 1, 2], /*cap*/ 9).expect("bank");
    let host = Host::new(expiry);
    let plan = selected.freeze_plan(&host.context).expect("selected plan");
    let authority = host.authority();
    let mut worker = host.worker(&authority);
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let original_owner = control.get("request").cloned();
    let original_wals = (
        fs::read(host.root.path().join("control")).expect("control"),
        fs::read(host.root.path().join("metrics")).expect("metrics"),
    );
    for other in [
        provider(Arc::clone(&source), /*cap*/ 3),
        bank_provider(Arc::clone(&source), &[2, 1, 0], /*cap*/ 9).expect("reordered bank"),
        bank_provider(Arc::clone(&source), &[0, 1, 2], /*cap*/ 10).expect("other budget"),
    ] {
        let wrong_plan = other.freeze_plan(&host.context).expect("other plan");
        let wrong_grant = host.signed(&wrong_plan);
        assert!(
            selected
                .run_authorized(SequenceReaderDispatchV1 {
                    worker: &mut worker,
                    control: &mut control,
                    context: &host.context,
                    signed: &wrong_grant,
                    resources: NeuronHostResourceSampleV1::default(),
                })
                .is_err()
        );
        assert_eq!(
            (
                fs::read(host.root.path().join("control")).expect("control"),
                fs::read(host.root.path().join("metrics")).expect("metrics")
            ),
            original_wals
        );
    }
    let signed = host.signed(&plan);
    let receipt = selected
        .run_authorized(SequenceReaderDispatchV1 {
            worker: &mut worker,
            control: &mut control,
            context: &host.context,
            signed: &signed,
            resources: NeuronHostResourceSampleV1::default(),
        })
        .expect("correct full-bank grant still usable");
    assert_eq!(
        (&receipt.drive_q24, &receipt.prediction_q24),
        (&vec![Q / 32, Q / 16, 3 * Q / 32], &vec![0; 3])
    );
    assert_eq!(control.get("request").cloned(), original_owner);
    assert!(!receipt.authority.grants_any());
    drop(worker);
    drop(control);
    let reloaded = bank_provider(source, &[0, 1, 2], /*cap*/ 9).expect("same immutable selections");
    let rebuilt = reloaded.freeze_plan(&host.context).expect("rebuilt plan");
    assert_eq!(rebuilt.digest(), plan.digest());
    let mut worker = host.worker(&authority);
    let mut control = host.control();
    let committed_wals = (
        fs::read(host.root.path().join("control")).expect("control"),
        fs::read(host.root.path().join("metrics")).expect("metrics"),
    );
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &rebuilt).expect("original full receipt"),
        Some(receipt)
    );
    assert!(matches!(
        reloaded.run_authorized(SequenceReaderDispatchV1 {
            worker: &mut worker,
            control: &mut control,
            context: &host.context,
            signed: &signed,
            resources: NeuronHostResourceSampleV1::default(),
        }),
        Err(SequenceProviderErrorV1::Control(
            NeuronFeatureControlErrorV2::ReconcileOnly
        ))
    ));
    assert_eq!(
        (
            fs::read(host.root.path().join("control")).expect("control"),
            fs::read(host.root.path().join("metrics")).expect("metrics")
        ),
        committed_wals
    );
}
