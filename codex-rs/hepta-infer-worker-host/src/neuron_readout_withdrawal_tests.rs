//! Same ordinary Agentd owner, same math journal and independently published
//! fixture policies. The fixed, dataset-independent baseline is generated from
//! its public coefficients before the withdrawal and never reads artifact A.
use super::*;
use codex_hepta_infer_core::NeuronFeatureRequestV1;

fn plan_for(
    n: &Fixture,
    req: &NeuronFeatureRequestV1,
    scope: Digest32,
    reservation: &str,
) -> NeuronMicrobatchPlanV1 {
    let mut identity = n.plan.snapshot.identity().clone();
    identity.source_digest = req.input_digest;
    identity.scope_digest = scope;
    let mut heads = n.plan.heads.clone();
    heads[0].request_id = req.request_id.clone();
    heads[0].reservation_id = id(reservation);
    NeuronMicrobatchPlanV1::freeze(
        n.plan.worker_id.clone(),
        Arc::new(
            NeuronFrozenFeatureV1::freeze(identity, req.feature_vector_q24.clone())
                .expect("valid feature"),
        ),
        n.plan.deadline_unix_ms,
        heads,
    )
    .expect("frozen plan")
}

fn distinct_grant(
    n: &Fixture,
    plan: &NeuronMicrobatchPlanV1,
    name: &str,
    nonce: u8,
) -> SignedFinalUseGrant {
    let mut signed = n.signed(plan);
    signed.grant.grant_id = name.into();
    signed.grant.nonce = [nonce; 32];
    signed.signature = n
        .signing
        .sign(&signed.grant.signing_bytes().expect("legal binding"))
        .to_bytes()
        .to_vec();
    signed
}

enum Protection {
    IssuerOnly,
    #[cfg(target_os = "linux")]
    Controlled {
        control: Box<crate::neuron_microbatch::readout::controlled_tests::ControlledPlanFixture>,
        peers: Box<crate::neuron_microbatch::controlled_delivery_fixture::DirectPeerConfiguration>,
    },
}

impl Protection {
    #[allow(clippy::too_many_arguments)]
    async fn execute<O: CellReadoutHostObserverV1>(
        &self,
        numeric: &Fixture,
        _parent: &Path,
        dispatch: RegisteredCellDispatchV1<O>,
        permit: codex_hepta_neuron::NeuronInferenceDispatchPermitV1,
        worker: &mut NeuronMicrobatchWorkerV1,
        plan: &NeuronMicrobatchPlanV1,
        grant_name: &str,
        nonce: u8,
    ) -> NeuronMicrobatchExecutionV1 {
        let resources = NeuronHostResourceSampleV1::default();
        match self {
            Self::IssuerOnly => {
                let grant = if grant_name == "registered-research-A" {
                    numeric.signed(plan)
                } else {
                    distinct_grant(numeric, plan, grant_name, nonce)
                };
                dispatch.execute(permit, worker, numeric.now, plan, &grant, resources)
            }
            #[cfg(target_os = "linux")]
            Self::Controlled { control, peers } => {
                let approved = control.approve_plan(plan, grant_name, [nonce; 32]);
                let before = control
                    .authority()
                    .capacity()
                    .expect("original ledger")
                    .used_nonces;
                let received =
                    crate::neuron_microbatch::controlled_delivery_fixture::deliver_for_test(
                        _parent, peers, plan, &approved,
                    )
                    .await
                    .expect("two actual local processes returned frozen approval");
                assert_eq!(control.authority().capacity().unwrap().used_nonces, before);
                dispatch.execute_controlled(
                    permit,
                    worker,
                    control.now(),
                    plan,
                    &received,
                    resources,
                )
            }
        }
        .expect("original registered worker completed exactly one call")
    }

    fn retry(
        &self,
        numeric: &Fixture,
        plan: &NeuronMicrobatchPlanV1,
        worker: &mut NeuronMicrobatchWorkerV1,
        reference: &mut ReferenceNeuronBatchBackendV1,
    ) {
        let resources = NeuronHostResourceSampleV1::default();
        let result = match self {
            Self::IssuerOnly => worker.run_authorized(
                numeric.now,
                plan,
                &distinct_grant(numeric, plan, "new-A-grant", /*nonce*/ 91),
                reference,
                resources,
            ),
            #[cfg(target_os = "linux")]
            Self::Controlled { control, .. } => worker.run_authorized_controlled(
                control.now(),
                plan,
                &control.approve_plan(plan, "new-A-grant", [91; 32]),
                reference,
                resources,
            ),
        };
        assert!(matches!(
            result,
            Err(NeuronMicrobatchErrorV1::RequestRetired)
        ));
    }
}

#[tokio::test]
async fn withdrawn_terminal_releases_the_same_owner_for_a_new_registered_task() {
    exercise_withdrawal(Protection::IssuerOnly).await;
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn controlled_private_delivery_retires_a_and_runs_distinct_same_name_b() {
    let control = crate::neuron_microbatch::readout::controlled_tests::ControlledPlanFixture::new();
    let peers =
        crate::neuron_microbatch::controlled_delivery_fixture::DirectPeerConfiguration::load()
            .expect("expected deployment identities");
    exercise_withdrawal(Protection::Controlled {
        control: Box::new(control),
        peers: Box::new(peers),
    })
    .await;
}

async fn exercise_withdrawal(protection: Protection) {
    let mut a = Case::new(/*lifetime_seconds*/ 300);
    #[cfg(target_os = "linux")]
    if let Protection::Controlled { control, .. } = &protection {
        a.numeric.authority = control.authority();
    }
    // Independently construct B's explicitly fixed five-dimensional baseline.
    // Matching numerical identity is a requirement of this same-runtime probe.
    let baseline = Fixture::new();
    let fixed = CellReadoutArtifactV1::from_bytes(
        &baseline.payload,
        baseline.definition.runtime.head_digest,
    )
    .expect("independent B");
    let now = now_seconds();
    let b = cell_reconstruction_artifact_manifest_v1(
        &baseline.definition,
        &fixed,
        CellReconstructionArtifactProfileV1 {
            artifact_id: id("independent-static-baseline"),
            producer_id: a.publisher.config.writer_lease.producer_id.clone(),
            training_code_digest: digest("constant-arithmetic-constructor-for-B"),
            provenance_mode: ProvenanceModeV1::DatasetIndependent,
            source_dataset_digests: vec![],
            created_at: now,
            expires_at: now + 300,
        },
        &[],
        now,
    )
    .expect("independent declaration");
    assert!(b.manifest.source_dataset_digests.is_empty());
    assert_eq!(baseline.definition.runtime, a.numeric.definition.runtime);
    a.owner
        .publish(
            a.publisher
                .request(&a.owner, &b, &baseline.payload)
                .expect("B writer request"),
        )
        .expect("B published before withdrawal");
    let (asnap, apayload) = a.publisher.files(&a.owner, &a.manifest).expect("A files");
    let (aselect, aver) = a
        .publisher
        .selection(&a.owner, &a.manifest, now + 600)
        .expect("A selected at latest head");
    let (bsnap, bpayload) = a.publisher.files(&a.owner, &b).expect("B files");
    let (bselect, bver) = a
        .publisher
        .selection(&a.owner, &b, now + 600)
        .expect("separate B selection");
    let (runtime, input_a) = runtime_and_input(&a.numeric, a._store.path(), "stable-math");
    let owner = Arc::new(Mutex::new(a.owner));
    let (aobserver, acalls) = a.numeric.observer(Observation::Success);
    let (dispatch, readback) = RegisteredCellDispatchV1::load_selected(
        Arc::clone(&owner),
        asnap,
        apayload,
        a.manifest,
        vec![],
        aselect,
        aver,
        &a.numeric.definition,
        aobserver,
    )
    .expect("A readback");
    let recorder = readback.withdrawal_recorder();
    let mut agent = codex_hepta_agentd::AgentdNeuronOwner::new(runtime, readback);
    let p = agent
        .begin_inference(input_a.clone(), Instant::now() + Duration::from_secs(20))
        .expect("A original admission");
    let mut run = agent.mark_inference_dispatched(&p).expect("A dispatch");
    let permit = run.take_dispatch_permit().expect("one A permit");
    let scope = permit.owner_scope_digest();
    let original_request = permit.feature_request();
    let plan = plan_for(&a.numeric, &original_request, scope, "A-reservation");
    a.numeric.plan = plan.clone();
    let mut worker = a.numeric.worker();
    assert!(recorder.record(&run, &mut worker).is_err());
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert_eq!(a.numeric.authority.capacity().unwrap().used_nonces, 0);
    let ack = protection
        .execute(
            &a.numeric,
            a._store.path(),
            dispatch,
            permit,
            &mut worker,
            &plan,
            "registered-research-A",
            /*nonce*/ 81,
        )
        .await;
    assert_eq!(a.numeric.authority.capacity().unwrap().used_nonces, 1);
    assert!(recorder.record(&run, &mut worker).is_err());
    assert_eq!(ack.metric_sequence, 2);
    let prepared = agent.finish_inference(&run).expect("A current preview");
    withdraw(&owner);
    assert!(matches!(
        agent.commit_prepared(prepared),
        Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
    ));
    assert!(agent.runtime().current_anchor().expect("journal").is_none());
    let record = recorder
        .record(&run, &mut worker)
        .expect("terminal and withdrawal reconciled");
    assert_eq!(record.event().terminal_head, ack.metric_head);
    assert_eq!(record.event().terminal_sequence, ack.metric_sequence);
    assert_eq!(record.event().execution_digest, ack.execution_digest);
    assert_eq!(record.event().plan_digest, plan.digest());
    assert_eq!(record.sequence(), 3);
    assert_eq!(
        recorder.record(&run, &mut worker).expect("idempotent"),
        record
    );
    assert_eq!(acalls.get(), (1, 1));
    drop(worker);
    #[cfg(target_os = "linux")]
    let protection = match protection {
        Protection::Controlled { control, peers } => {
            // Release the last worker-side clone before reopening the authority's
            // own retained claims and external frontier. The independent fixture
            // handle is only a placeholder and is never used for a claim.
            a.numeric.authority = baseline.authority.clone();
            let cold = Box::new((*control).into_cold());
            a.numeric.authority = cold.authority();
            assert_eq!(a.numeric.authority.capacity().unwrap().used_nonces, 1);
            Protection::Controlled {
                control: cold,
                peers,
            }
        }
        Protection::IssuerOnly => Protection::IssuerOnly,
    };
    let mut worker = a.numeric.worker();
    assert_eq!(worker.metrics.recorded_sequence(), 3);
    assert!(
        worker
            .metrics
            .retired_requests()
            .contains(&record)
            .expect("cold exact retired record")
    );
    let replay = plan_for(
        &a.numeric,
        &original_request,
        scope,
        "A-different-reservation",
    );
    assert_ne!(replay.digest(), plan.digest());
    let mut reference = ReferenceNeuronBatchBackendV1::default();
    protection.retry(&a.numeric, &replay, &mut worker, &mut reference);
    assert_eq!(a.numeric.authority.capacity().unwrap().used_nonces, 1);
    assert_eq!(worker.metrics.recorded_sequence(), 3);
    assert_eq!(reference.batch_invocations, 0);
    let (bobserver, bcalls) = baseline.observer(Observation::Success);
    let (dispatch_b, mut read_b) = RegisteredCellDispatchV1::load_selected(
        Arc::clone(&owner),
        bsnap,
        bpayload,
        b,
        vec![],
        bselect,
        bver,
        &baseline.definition,
        bobserver,
    )
    .expect("B eligible after A dataset withdrawal");
    read_b.bind_worker(&worker).expect("original cold WAL");
    assert_eq!(
        agent
            .retire_withdrawn_inference(&run, &mut read_b)
            .expect("rotate same owner"),
        record
    );
    assert!(
        agent
            .runtime()
            .current_anchor()
            .expect("same journal")
            .is_none()
    );
    assert!(matches!(
        agent.begin_inference(input_a.clone(), Instant::now() + Duration::from_secs(20)),
        Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
    ));
    // B has the same local name, subject, objective, clock and numerical generation.
    // Its new actual feature value changes the canonical input independently of scheduling.
    let mut input_b = input_a;
    let old = input_b.semantic_digest().expect("A semantic identity");
    input_b.feature_vector_q24[0] += Q / 4;
    input_b.input_feature_digest = canonical_feature_vector_digest_v1(&input_b.feature_vector_q24);
    assert_ne!(old, input_b.semantic_digest().expect("new real B features"));
    println!(
        "before admitting distinct B: A {:?}, protected retry calls {}, B {:?}, synced withdrawal {}",
        acalls.get(),
        reference.batch_invocations,
        bcalls.get(),
        record.sequence()
    );
    let start_b = agent
        .begin_inference(input_b, Instant::now() + Duration::from_secs(20))
        .expect("distinct actual B input entered original scope at sequence 1");
    let mut run_b = agent
        .mark_inference_dispatched(&start_b)
        .expect("B dispatch");
    let permit_b = run_b.take_dispatch_permit().expect("one B permit");
    let plan_b = plan_for(
        &a.numeric,
        &permit_b.feature_request(),
        scope,
        "B-reservation",
    );
    let ack_b = protection
        .execute(
            &a.numeric,
            a._store.path(),
            dispatch_b,
            permit_b,
            &mut worker,
            &plan_b,
            "legal-B-grant",
            /*nonce*/ 92,
        )
        .await;
    assert_eq!(a.numeric.authority.capacity().unwrap().used_nonces, 2);
    let preview_b = agent
        .finish_inference(&run_b)
        .expect("fresh eligible B read");
    let expected = preview_b.checkpoint().digest();
    agent
        .commit_prepared(preview_b)
        .expect("same owner journal/witness commit B");
    assert_eq!(
        agent
            .runtime()
            .current_anchor()
            .expect("journal")
            .expect("first real checkpoint")
            .checkpoint_digest,
        expected
    );
    assert_eq!(ack_b.metric_sequence, 5);
    assert_eq!(worker.metrics.completed_execution_count(), 2);
    assert_eq!(acalls.get(), (1, 1));
    assert_eq!(bcalls.get(), (1, 1));
    println!(
        "A kernel begin/end {:?}; B kernel begin/end {:?}; WAL original terminal {}, withdrawal {}, B terminal {}; mathematical checkpoint sequence 1",
        acalls.get(),
        bcalls.get(),
        ack.metric_sequence,
        record.sequence(),
        ack_b.metric_sequence
    );
}
