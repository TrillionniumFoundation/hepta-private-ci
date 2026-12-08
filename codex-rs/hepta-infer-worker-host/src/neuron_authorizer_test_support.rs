//! Controlled model/issuer facts around real transport, math and owner stores.
//! Numerical definition copied unchanged from C1 c54a778, whose fixture blob is
//! 9c86aa4dc3aecf887e5ca0461e2aa4bc05455691. These are not measured host identities.

use super::*;
use std::cell::Cell;
use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::PermissionsExt;
use std::process::Stdio;
use std::rc::Rc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_neuron::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tokio::net::UnixListener;

pub(super) const Q: i64 = 1 << 24;
pub(super) type Calls = Rc<Cell<(usize, usize)>>;
pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub(super) fn unix_ms() -> u64 {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_millis(),
    )
    .unwrap()
}

pub(super) struct Observer {
    calls: Calls,
    facts: CellReadoutHostObservationV1,
}
impl CellReadoutHostObserverV1 for Observer {
    fn begin(&mut self, _: &NeuronModelRequestV1) -> std::result::Result<(), NeuronModelError> {
        let (a, b) = self.calls.get();
        self.calls.set((a + 1, b));
        Ok(())
    }
    fn finish(
        &mut self,
        _: &NeuronModelRequestV1,
    ) -> std::result::Result<CellReadoutHostObservationV1, NeuronModelError> {
        let (a, b) = self.calls.get();
        self.calls.set((a, b + 1));
        Ok(self.facts.clone())
    }
}

pub(super) struct ModelFixture {
    pub definition: CellDefinitionV1,
    pub plan: NeuronMicrobatchPlanV1,
    pub now: u64,
    pub metrics_path: PathBuf,
    payload: Vec<u8>,
}
impl ModelFixture {
    pub fn new(root: &Path) -> Self {
        let artifact = CellReadoutArtifactV1::new(
            digest("fixture-feature-schema").into_array(),
            (0..5).map(|n| format!("weight-{n}")).collect(),
            vec![Q / 2, -Q / 2, Q, 0, Q / 4],
        )
        .expect("artifact");
        let head = artifact.digest().expect("artifact digest");
        let generation = Generation::new(artifact.generation).expect("generation");
        let native = SparseConfig {
            model_digest: head,
            normalization_digest: digest("normalizer"),
            generation,
            width: 5,
            top_k: 1,
            temporal_decay_q24: Q / 2,
            inhibition_gain_q24: Q,
            inhibition: Vec::new(),
            activity_decay_q24: 0,
            target_activity_q24: Q / 8,
            threshold_rate_q24: Q / 8,
            threshold_min_q24: -Q,
            threshold_max_q24: Q,
            eligibility_decay_q24: Q / 2,
        };
        let runtime = NeuronRuntimeConfigV1 {
            config_id: id("reconstruction-config"),
            generation,
            model_id: id("reconstruction-model"),
            model_manifest_digest: cell_readout_reconstruction_manifest_v1(&artifact)
                .expect("semantic reconstruction manifest"),
            encoder_digest: Digest32::from_array(artifact.feature_schema),
            head_digest: head,
            weights_digest: head,
            tokenizer_digest: digest("tokenizer"),
            preprocessor_digest: digest("preprocessor"),
            quantization_digest: digest("quantization"),
            runtime_digest: digest("runtime"),
            device_digest: digest("device"),
            normalization_digest: native.normalization_digest,
            native_config_digest: native.digest().expect("native profile"),
            input_feature_dimension: 5,
            state_width: 5,
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: digest("fixture-calibration"),
                ood_artifact_digest: digest("fixture-ood"),
                generation,
                valid_from_sequence: 1,
                expires_after_sequence: 32,
                zero_confidence_error_q24: 16 * Q,
                maximum_in_domain_error_q24: 8 * Q,
                minimum_confidence_ppm: 500_000,
                maximum_ood_ppm: 500_000,
                minimum_active_ppm: 100_000,
                maximum_active_ppm: 300_000,
                maximum_projection_count: 8,
                measured_ece_ppm: 1000,
                maximum_ece_ppm: 50_000,
                measured_false_acceptance_ppm: 1000,
                maximum_false_acceptance_ppm: 20_000,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 1_000_000,
                p99_latency_micros: 2_000_000,
                transient_allocation_bytes: 16384,
                checkpoint_bytes: 8192,
                write_amplification_ppm: 4_000_000,
            },
        };
        let definition = CellDefinitionV1 {
            cell_id: id("reconstruction-cell"),
            bundle_digest: digest("fixture-bundle"),
            state_schema_digest: digest("state-schema"),
            runtime,
            native,
            candidates: vec![
                CellCandidateV1 {
                    candidate_id: id("action"),
                    activation_index: 0,
                    kind: CellCandidateKindV1::Action,
                },
                CellCandidateV1 {
                    candidate_id: id("abstain"),
                    activation_index: 4,
                    kind: CellCandidateKindV1::Abstain,
                },
            ],
            max_input_bytes: 256,
            max_queue_age_micros: 1000,
            max_resident_bytes: 16384,
        };

        let now = unix_ms();
        let snapshot = NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: id("fixture-subject"),
                scope_digest: digest("fixture-scope"),
                ndu_snapshot_digest: digest("fixture-ndu"),
                generation,
                authority_epoch: 1,
                encoder_digest: definition.runtime.encoder_digest,
                tokenizer_digest: definition.runtime.tokenizer_digest,
                normalizer_digest: definition.runtime.normalization_digest,
                source_digest: digest("complete-fixture-input-identity"),
            },
            vec![Q, -Q, Q / 2, 2 * Q, -Q],
        )
        .unwrap();
        let plan = NeuronMicrobatchPlanV1::freeze(
            id("reconstruction-worker"),
            Arc::new(snapshot),
            now + 60_000,
            vec![NeuronBatchHeadV1 {
                request_id: id("reconstruction-request"),
                reservation_id: id("reconstruction-reservation"),
                head_digest: head,
                expected_width: 5,
            }],
        )
        .unwrap();
        Self {
            definition,
            plan,
            now,
            metrics_path: root.join("metrics.wal"),
            payload: artifact.to_bytes().unwrap(),
        }
    }
    pub fn worker(&self, issuer: &UnixNeuronFinalUseAuthorizerV1) -> NeuronMicrobatchWorkerV1 {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(&self.metrics_path)
            .unwrap();
        let metrics = NeuronMetricsGroupCommitWriterV1::open(
            file,
            digest("fixture-scope"),
            self.definition.runtime.generation,
        )
        .unwrap();
        issuer
            .new_worker(
                id("reconstruction-worker"),
                self.definition.runtime.generation,
                digest("fixture-scope"),
                metrics,
            )
            .unwrap()
    }
    pub fn bytes(&self) -> Vec<u8> {
        std::fs::read(&self.metrics_path).unwrap()
    }
    pub fn model(&self) -> (CellReconstructionWorkerV1<Observer>, Calls) {
        let calls = Rc::new(Cell::new((0, 0)));
        let r = &self.definition.runtime;
        let facts = CellReadoutHostObservationV1 {
            runtime_tuple: NeuronModelRuntimeTupleV1 {
                model_id: r.model_id.clone(),
                model_manifest_digest: r.model_manifest_digest,
                weights_digest: r.weights_digest,
                tokenizer_digest: r.tokenizer_digest,
                preprocessor_digest: r.preprocessor_digest,
                quantization_digest: r.quantization_digest,
                runtime_digest: r.runtime_digest,
                device_digest: r.device_digest,
            },
            resident_bytes: 128,
            transient_allocation_bytes: 256,
            queue_age_micros: 3,
        };
        let model = CellReconstructionWorkerV1::from_bytes(
            &self.definition,
            &self.payload,
            r.head_digest,
            Observer {
                calls: Rc::clone(&calls),
                facts,
            },
        )
        .unwrap();
        (model, calls)
    }
    pub fn request(&self) -> NeuronFeatureRequestV1 {
        let r = &self.definition.runtime;
        NeuronFeatureRequestV1 {
            request_id: id("reconstruction-request"),
            generation: r.generation,
            model_id: r.model_id.clone(),
            encoder_digest: r.encoder_digest,
            head_digest: r.head_digest,
            weights_digest: r.weights_digest,
            input_digest: digest("complete-fixture-input-identity"),
            feature_vector_q24: vec![Q, -Q, Q / 2, 2 * Q, -Q],
            expected_output_width: 5,
        }
    }
}
pub(super) struct IssuerFixture {
    pub root: tempfile::TempDir,
    pub config: NeuronFinalUseAuthorizerConfigV1,
    pub clock: Arc<dyn AuthorityClock>,
    pub frontier: Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>,
    signing: SigningKey,
    peer: tokio::process::Child,
    backend: PathBuf,
}
impl IssuerFixture {
    pub async fn new() -> Result<Self> {
        let root = tempfile::tempdir().unwrap();
        std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
        let signing = SigningKey::from_bytes(&[91; 32]);
        let revocations = FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        };
        let frontier = Arc::new(
            FileAuthorityFrontierStoreV1::create(
                private_dir(root.path(), "frontier"),
                "fixture-neuron-issuer".to_owned(),
                FinalUseFrontier::for_initial_head(&revocations).unwrap(),
            )
            .unwrap(),
        );
        let clock_floor = Arc::new(
            FileAuthorityFrontierStoreV1::create(
                private_dir(root.path(), "clock"),
                "fixture-neuron-clock".to_owned(),
                0_u64,
            )
            .unwrap(),
        );
        let clock = Arc::new(
            HostAnchoredAuthorityClockV1::from_host(
                "fixture-neuron-clock".to_owned(),
                HostAuthorityClockPolicyV1 {
                    maximum_anchor_age: Duration::from_secs(120),
                    maximum_wall_clock_skew: Duration::from_secs(30),
                },
                clock_floor,
            )
            .unwrap(),
        );
        let executable = if codex_utils_cargo_bin::runfiles_available() {
            codex_utils_cargo_bin::find_resource!("test_final_use_issuer")?
        } else {
            codex_utils_cargo_bin::cargo_bin("test_final_use_issuer")?
        };
        let frontend = root.path().join("issuer.sock");
        let backend = root.path().join("signer.sock");
        let mut peer = tokio::process::Command::new(&executable)
            .arg("--proxy")
            .arg(&frontend)
            .arg(&backend)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .kill_on_drop(true)
            .spawn()?;
        let mut ready = [0_u8; 6];
        timeout(
            Duration::from_secs(10),
            peer.stdout
                .as_mut()
                .ok_or("missing peer stdout")?
                .read_exact(&mut ready),
        )
        .await??;
        assert_eq!(&ready, b"ready\n");
        let pid = peer.id().ok_or("peer exited before identity capture")?;
        let before = Instant::now();
        let actual = capture_issuer_process_identity(pid)?;
        println!(
            "C3_PEER_IDENTITY {}",
            serde_json::json!({
            "pid":pid,"executable_bytes":std::fs::metadata(&executable)?.len(),
            "executable_sha256":actual.executable_sha256,"capture_micros":before.elapsed().as_micros(),
            "source":"actual separate small test peer; signing remains controlled in parent fixture"})
        );
        let config = NeuronFinalUseAuthorizerConfigV1 {
            schema_version: 1,
            issuer_socket: frontend,
            issuer_uid: rustix::process::geteuid().as_raw(),
            issuer_timeout_ms: 10_000,
            issuer_process_identity: IssuerProcessIdentityConfig {
                executable_sha256: actual.executable_sha256,
                cgroup_sha256: actual.cgroup_sha256,
                boot_id_sha256: actual.boot_id_sha256,
            },
            authority_state_dir: root.path().join("authority"),
            signer_id: "fixture-neuron-issuer".to_owned(),
            issuer_keys: vec![NeuronFinalUseIssuerKeyV1 {
                key_id: "fixture-key".to_owned(),
                verifying_key: signing.verifying_key().to_bytes(),
                not_before_authority_epoch: 1,
                not_after_authority_epoch: 2,
            }],
            revocations,
        };
        Ok(Self {
            root,
            config,
            clock,
            frontier,
            signing,
            peer,
            backend,
        })
    }
    pub fn client(&self) -> UnixNeuronFinalUseAuthorizerV1 {
        let path = self.root.path().join("client.json");
        std::fs::write(&path, serde_json::to_vec(&self.config).unwrap()).unwrap();
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600)).unwrap();
        UnixNeuronFinalUseAuthorizerV1::open(&path, self.clock.clone(), self.frontier.clone())
            .unwrap()
    }
    pub async fn request(
        &self,
        client: &UnixNeuronFinalUseAuthorizerV1,
        plan: &NeuronMicrobatchPlanV1,
    ) -> Result<SignedFinalUseGrant> {
        let start = Instant::now();
        let result = client.request_grant(plan).await;
        println!(
            "C3_REQUEST_COST {}",
            serde_json::json!({
            "elapsed_micros":start.elapsed().as_micros(),"timeout_ms":self.config.issuer_timeout_ms,
            "scope":"complete request_grant including pre/post process pin and revocation synchronization",
            "result":result.as_ref().map(|_|"proposal".to_owned()).unwrap_or_else(std::string::ToString::to_string)})
        );
        result
    }
    pub async fn finish(mut self) -> Result<()> {
        drop(self.peer.stdin.take());
        if !timeout(Duration::from_secs(10), self.peer.wait())
            .await??
            .success()
        {
            return Err("test peer failed its controlled shutdown".into());
        }
        Ok(())
    }
    pub fn serve(
        &self,
        plan: &NeuronMicrobatchPlanV1,
        replies: Vec<Reply>,
    ) -> (tokio::task::JoinHandle<Result<()>>, Arc<AtomicUsize>) {
        let listener = UnixListener::bind(&self.backend).unwrap();
        std::fs::set_permissions(&self.backend, std::fs::Permissions::from_mode(0o660)).unwrap();
        let expected = plan.final_use_binding();
        let signer = self.signing.clone();
        let calls = Arc::new(AtomicUsize::new(0));
        let observed = calls.clone();
        let task = tokio::spawn(async move {
            for reply in replies {
                let (mut stream, _) = listener.accept().await?;
                let mut length = [0_u8; 4];
                if matches!(reply, Reply::DisconnectBeforeRequest) {
                    assert!(stream.read_exact(&mut length).await.is_err());
                    continue;
                }
                stream.read_exact(&mut length).await?;
                let len = usize::try_from(u32::from_be_bytes(length))?;
                assert!(len > 0 && len <= MAX_REQUEST_BYTES);
                let mut bytes = vec![0; len];
                stream.read_exact(&mut bytes).await?;
                let request: IssuerRequest = serde_json::from_slice(&bytes)?;
                assert_eq!(request.schema_version, AUTHORITY_PORT_SCHEMA_VERSION);
                assert_eq!(request.operation, "neuron.microbatch.worker.v1");
                assert_eq!(request.binding, expected);
                observed.fetch_add(1, Ordering::SeqCst);
                if matches!(reply, Reply::NoReply) {
                    let mut extra = [0_u8; 1];
                    assert_eq!(
                        stream.read(&mut extra).await?,
                        0,
                        "caller closes the unanswered exchange"
                    );
                    assert!(
                        timeout(Duration::from_millis(100), listener.accept())
                            .await
                            .is_err(),
                        "no second connection or fallback after the timed-out exchange"
                    );
                    continue;
                }
                if matches!(reply, Reply::Oversized) {
                    stream
                        .write_all(&u32::try_from(MAX_RESPONSE_BYTES + 1)?.to_be_bytes())
                        .await?;
                    stream.flush().await?;
                    continue;
                }
                let bytes = if matches!(reply, Reply::Malformed) {
                    b"{".to_vec()
                } else {
                    serde_json::to_vec(&response(&signer, request.binding, reply)?)?
                };
                stream
                    .write_all(&u32::try_from(bytes.len())?.to_be_bytes())
                    .await?;
                stream.write_all(&bytes).await?;
                stream.flush().await?;
            }
            Ok(())
        });
        (task, calls)
    }
}
fn private_dir(root: &Path, name: &str) -> File {
    let path = root.join(name);
    std::fs::create_dir(&path).unwrap();
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o700)).unwrap();
    File::open(path).unwrap()
}

#[derive(Clone, Copy)]
pub(super) enum Reply {
    Grant,
    WrongBinding(u8),
    Revoked,
    Expired,
    Forged,
    Denied,
    Stale,
    WrongSchema,
    Ambiguous,
    Oversized,
    Malformed,
    NoReply,
    DisconnectBeforeRequest,
}
fn response(
    signer: &SigningKey,
    mut binding: FinalUseBinding,
    reply: Reply,
) -> Result<IssuerResponse> {
    let now = unix_ms();
    let mut head = FinalUseRevocations {
        authority_epoch: 1,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    if matches!(reply, Reply::Revoked | Reply::Denied) {
        head.revision = 2;
        head.revoked_grant_ids
            .insert("fixture-neuron-grant".to_owned());
    }
    if matches!(reply, Reply::Denied) {
        return Ok(IssuerResponse {
            schema_version: 1,
            revocations: head,
            grant: None,
            denial_reason: Some("fixture policy denied".to_owned()),
        });
    }
    if let Reply::WrongBinding(field) = reply {
        match field {
            0 => binding.subject_id = "other-subject".to_owned(),
            1 => binding.destination_id = "runtime.codex.turn_start".to_owned(),
            2 => binding.request_sha256 = [1; 32],
            3 => binding.scope_sha256 = [2; 32],
            4 => binding.payload_sha256 = [3; 32],
            _ => unreachable!(),
        }
    }
    let expired = matches!(reply, Reply::Expired);
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "fixture-neuron-issuer".to_owned(),
        authority_epoch: 1,
        grant_id: "fixture-neuron-grant".to_owned(),
        nonce: [94; 32],
        binding,
        not_before_unix_ms: now.saturating_sub(3_000),
        expires_at_unix_ms: if expired {
            now.saturating_sub(2_000)
        } else {
            now + 30_000
        },
    };
    let forged = SigningKey::from_bytes(&[92; 32]);
    let key = if matches!(reply, Reply::Forged) {
        &forged
    } else {
        signer
    };
    let signature = key.sign(&grant.signing_bytes()?).to_bytes().to_vec();
    Ok(IssuerResponse {
        schema_version: if matches!(reply, Reply::WrongSchema) {
            2
        } else {
            1
        },
        revocations: head,
        grant: Some(SignedFinalUseGrant { grant, signature }),
        denial_reason: matches!(reply, Reply::Ambiguous).then(|| "ambiguous outcome".to_owned()),
    })
}
