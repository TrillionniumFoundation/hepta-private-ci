use super::*;

use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_agentd::AGENTD_CONTROL_SCHEMA_VERSION;
use codex_hepta_agentd::AgentCancellationDisposition;
use codex_hepta_agentd::AgentRunCancellation;
use codex_hepta_agentd::AgentRunPhase;
use codex_hepta_agentd::AgentRunReceipt;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdMethod;
use codex_hepta_agentd::AgentdPayload;
use codex_hepta_agentd::AgentdRequest;
use codex_hepta_agentd::AgentdResponse;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::native::NativeAbortOwnerAttempt;
use codex_hepta_infer_core::durable_control::native::NativeCancelledOwnerPredecessor;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeOwnerDispatchBinding;
use codex_hepta_infer_core::durable_control::native::NativePreEffectAbortToken;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::net::UnixListener;
use tokio::task::JoinHandle;

use crate::native_app_server::NativeWorkerConfig;
use crate::native_app_server::pre_effect_abort::BoundOwnerDispatch;

const REQUEST_ID: &str = "pending-runtime-request";
const STOP_REASON: &str = "owner fence drift";
const WORKER_GENERATION: u64 = 4;
const FLEET_GENERATION: u64 = 7;

struct OwnerExchange {
    expected: AgentdMethod,
    response: Option<AgentdPayload>,
}

struct Fixture {
    _directory: tempfile::TempDir,
    journal: PathBuf,
    listener: Option<UnixListener>,
    driver: AppServerModelDriver,
    owner: NativeOwnerDispatchBinding,
    intelligence: NativeIntelligenceRunBinding,
}

impl Fixture {
    fn new() -> Result<Self> {
        let directory = tempfile::tempdir()?;
        let socket = directory.path().join("owner.sock");
        let listener = UnixListener::bind(&socket)?;
        let owner = NativeOwnerDispatchBinding {
            run_id: "run.pending".to_string(),
            pre_dispatch_revision: 2,
            dispatch_digest: "c".repeat(/*n*/ 64),
            generation: FLEET_GENERATION,
            context_digest: "a".repeat(/*n*/ 64),
            compilation_receipt_digest: "b".repeat(/*n*/ 64),
        };
        let intelligence = NativeIntelligenceRunBinding {
            run_id: owner.run_id.clone(),
            expected_revision: owner.pre_dispatch_revision,
            context_digest: owner.context_digest.clone(),
            envelope_digest: owner.compilation_receipt_digest.clone(),
        };
        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: socket,
            agent_id: AgentId::parse("00000000-0000-4000-8000-000000000001")?,
            generation: WORKER_GENERATION,
            model: "model".to_string(),
            timeout: Duration::from_secs(/*secs*/ 5),
        })?;
        Ok(Self {
            journal: directory.path().join("journal"),
            _directory: directory,
            listener: Some(listener),
            driver,
            owner,
            intelligence,
        })
    }

    fn dispatched(&self) -> Result<(DurableInferenceControl, NativePreEffectAbortToken)> {
        let mut control = DurableInferenceControl::open(&self.journal, /*capacity*/ 8)?;
        control.reserve_native(
            NativeRequest {
                request_id: REQUEST_ID.to_string(),
                principal_id: self.driver.config.agent_id.to_string(),
                worker_generation: WORKER_GENERATION,
                model: "model".to_string(),
                payload_digest: native_source_payload_digest(
                    "prompt",
                    /*context_query*/ &None,
                    &self.driver.config.agentd_socket,
                    self.driver.config.timeout.as_millis(),
                    Some(&self.intelligence),
                )?,
            },
            /*maximum_in_flight*/ 1,
        )?;
        let dispatch: NativeDispatch = serde_json::from_value(serde_json::json!({
            "thread_id": "thread-1",
            "model_provider": "provider",
            "context_digest": "b".repeat(/*n*/ 64),
            "agent_run_id": self.owner.run_id,
            "agent_dispatch_binding_digest": self.owner.dispatch_digest,
            "agent_expected_dispatch_revision": self.owner.pre_dispatch_revision,
        }))?;
        let (_, token) = control.dispatch_native_with_pre_effect_abort_bound(
            REQUEST_ID,
            dispatch,
            self.owner.clone(),
        )?;
        Ok((control, token))
    }

    fn receipt(
        &self,
        phase: AgentRunPhase,
        revision: u64,
        proof_digest: &str,
        reason: &str,
    ) -> AgentRunReceipt {
        let cancelled = phase == AgentRunPhase::Cancelled;
        let cancelling = phase == AgentRunPhase::Cancelling;
        let bound = phase != AgentRunPhase::ContextAttached;
        AgentRunReceipt {
            run_id: self.owner.run_id.clone(),
            revision,
            phase,
            context_digest: Some(self.owner.context_digest.clone()),
            compilation_receipt_digest: Some(self.owner.compilation_receipt_digest.clone()),
            dispatch_binding_digest: bound.then(|| self.owner.dispatch_digest.clone()),
            pre_effect_abort_digest: bound.then(|| proof_digest.to_string()),
            authority_epoch: 9,
            generation: FLEET_GENERATION,
            fence_digest: "e".repeat(/*n*/ 64),
            deadline_ms: 10_000,
            cancel_reason: (cancelled || cancelling || phase == AgentRunPhase::Indeterminate)
                .then(|| reason.to_string()),
            cancel_ack_deadline_ms: if cancelling { Some(30_000) } else { None },
            pre_effect_aborted: cancelled,
            terminal_observed: cancelled,
            idempotent: false,
        }
    }

    fn abort_request(&self, revision: u64, nonce: &str, reason: &str) -> AgentdMethod {
        AgentdMethod::RunAbortBeforeEffect {
            run_id: self.owner.run_id.clone(),
            expected_revision: revision,
            dispatch_binding_digest: self.owner.dispatch_digest.clone(),
            pre_effect_abort_nonce: nonce.to_string(),
            reason: reason.to_string(),
        }
    }

    fn status_request(&self) -> AgentdMethod {
        AgentdMethod::RunStatus {
            run_id: self.owner.run_id.clone(),
        }
    }

    fn serve(&mut self, exchanges: Vec<OwnerExchange>) -> JoinHandle<Vec<AgentdMethod>> {
        let listener = self.listener.take().expect("one owner server");
        let agent_id = self.driver.config.agent_id.clone();
        let journal = self.journal.clone();
        tokio::spawn(async move {
            let mut requests = Vec::new();
            for exchange in exchanges {
                let (stream, _) =
                    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), listener.accept())
                        .await
                        .expect("owner request deadline")
                        .expect("owner connection");
                let (reader, mut writer) = stream.into_split();
                let mut reader = BufReader::new(reader);
                let mut line = String::new();
                reader.read_line(&mut line).await.expect("request frame");
                let request: AgentdRequest = serde_json::from_str(&line).expect("typed request");
                assert_eq!(request.spawn_generation, WORKER_GENERATION);
                assert_eq!(request.method, exchange.expected);
                let journal_text =
                    std::fs::read_to_string(&journal).expect("durable intent before owner RPC");
                let events: Vec<serde_json::Value> = journal_text
                    .lines()
                    .filter_map(|line| line.strip_prefix("native-v1|"))
                    .map(|line| {
                        serde_json::from_str::<serde_json::Value>(line).expect("journal JSON")
                    })
                    .collect();
                assert!(
                    events
                        .iter()
                        .any(|event| event["PrepareAbortBeforeEffect"]["request_id"] == REQUEST_ID)
                );
                if let AgentdMethod::RunAbortBeforeEffect {
                    expected_revision,
                    reason,
                    ..
                } = &request.method
                {
                    let binding = events
                        .iter()
                        .rev()
                        .find_map(|event| event.get("BindAbortOwner"))
                        .expect("owner CAS binding persisted before its RPC");
                    assert_eq!(binding["request_id"], REQUEST_ID);
                    let persisted: NativeAbortOwnerAttempt =
                        serde_json::from_value(binding["attempt"].clone())
                            .expect("typed owner CAS binding");
                    assert_eq!(
                        persisted,
                        NativeAbortOwnerAttempt {
                            expected_revision: *expected_revision,
                            cancel_reason: reason.clone(),
                        }
                    );
                }
                requests.push(request.method);
                if let Some(payload) = exchange.response {
                    let response = AgentdResponse {
                        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                        request_id: request.request_id,
                        agent_id: agent_id.clone(),
                        spawn_generation: WORKER_GENERATION,
                        current_generation: FLEET_GENERATION,
                        payload,
                    };
                    let mut bytes = serde_json::to_vec(&response).expect("response frame");
                    bytes.push(b'\n');
                    writer.write_all(&bytes).await.expect("response write");
                }
            }
            requests
        })
    }

    async fn resume(&self, control: &mut DurableInferenceControl) -> Result<NativeRunOutput> {
        self.driver
            .run_intelligence(
                control,
                NativeAdmission {
                    request_id: REQUEST_ID.to_string(),
                    maximum_in_flight: 1,
                },
                "prompt".to_string(),
                /*context_query*/ None,
                self.intelligence.clone(),
                &CancellationToken::new(),
            )
            .await
    }
}

#[tokio::test]
async fn crash_after_abort_intent_reopens_and_tombstones_only_the_exact_predecessor() -> Result<()>
{
    let mut fixture = Fixture::new()?;
    let (mut control, token) = fixture.dispatched()?;
    let digest = token.proof_digest();
    let nonce = token.proof_nonce_hex();
    let pending = control.prepare_native_abort_before_effect(token, STOP_REASON.to_string())?;
    drop(control);
    let status = fixture.status_request();
    let abort = fixture.abort_request(/*revision*/ 2, &nonce, STOP_REASON);
    let exchanges = vec![
        OwnerExchange {
            expected: status.clone(),
            response: Some(AgentdPayload::RunStatus {
                run: Some(fixture.receipt(
                    AgentRunPhase::ContextAttached,
                    /*revision*/ 2,
                    &digest,
                    STOP_REASON,
                )),
            }),
        },
        OwnerExchange {
            expected: abort.clone(),
            response: Some(AgentdPayload::RunCancellation(AgentRunCancellation {
                disposition: AgentCancellationDisposition::CancelledBeforeEffect,
                receipt: fixture.receipt(
                    AgentRunPhase::Cancelled,
                    /*revision*/ 3,
                    &digest,
                    STOP_REASON,
                ),
            })),
        },
    ];
    let server = fixture.serve(exchanges);
    let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
    assert_eq!(reopened.native_record(REQUEST_ID), Some(&pending));
    assert!(
        fixture
            .resume(&mut reopened)
            .await
            .unwrap_err()
            .to_string()
            .contains("request stopped before effect entry")
    );
    let mut released = pending;
    released.revision += 2;
    released.state = NativeReservationState::Released;
    released.pre_effect_abort_pending = false;
    released.pre_effect_abort_owner = Some(NativeAbortOwnerAttempt {
        expected_revision: 2,
        cancel_reason: STOP_REASON.to_string(),
    });
    assert_eq!(reopened.native_record(REQUEST_ID), Some(&released));
    assert_eq!(server.await?, vec![status, abort]);
    Ok(())
}

#[tokio::test]
async fn lost_abort_ack_keeps_capacity_until_reopened_status_proves_exact_completion() -> Result<()>
{
    for (phase, revision, owner_reason) in [
        (AgentRunPhase::Dispatched, 3, STOP_REASON),
        (AgentRunPhase::Cancelling, 4, "owner drain"),
        (AgentRunPhase::Indeterminate, 5, "owner drain"),
    ] {
        let mut fixture = Fixture::new()?;
        let (mut control, token) = fixture.dispatched()?;
        let digest = token.proof_digest();
        let nonce = token.proof_nonce_hex();
        let abort = fixture.abort_request(revision, &nonce, owner_reason);
        let status = fixture.status_request();
        let exchanges = vec![
            OwnerExchange {
                expected: status.clone(),
                response: Some(AgentdPayload::RunStatus {
                    run: Some(fixture.receipt(phase, revision, &digest, owner_reason)),
                }),
            },
            OwnerExchange {
                expected: abort.clone(),
                response: None,
            },
            OwnerExchange {
                expected: status.clone(),
                response: None,
            },
            OwnerExchange {
                expected: status.clone(),
                response: Some(AgentdPayload::RunStatus {
                    run: Some(fixture.receipt(
                        AgentRunPhase::Cancelled,
                        revision + 1,
                        &digest,
                        owner_reason,
                    )),
                }),
            },
        ];
        let server = fixture.serve(exchanges);
        let owner = AgentdClient::new(
            fixture.driver.config.agentd_socket.clone(),
            fixture.driver.config.agent_id.clone(),
            WORKER_GENERATION,
        )?;
        let bound = BoundOwnerDispatch {
            owner: &owner,
            binding: Some(&fixture.owner),
        };
        assert!(
            bound
                .abort_before_effect(&mut control, token, STOP_REASON.to_string())
                .await
                .is_err()
        );
        let pending = control
            .native_record(REQUEST_ID)
            .cloned()
            .expect("retained intent");
        assert!(pending.pre_effect_abort_pending);
        assert_eq!(pending.state, NativeReservationState::Dispatching);
        assert_eq!(
            pending.pre_effect_abort_owner,
            Some(NativeAbortOwnerAttempt {
                expected_revision: revision,
                cancel_reason: owner_reason.to_string(),
            })
        );
        let mut another = pending.request.clone();
        another.request_id = "other".to_string();
        assert_eq!(
            control.reserve_native(another, /*maximum_in_flight*/ 1),
            Err(codex_hepta_infer_core::durable_control::Error::CapacityExceeded)
        );
        drop(control);
        let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
        assert_eq!(reopened.native_record(REQUEST_ID), Some(&pending));
        assert!(
            fixture
                .resume(&mut reopened)
                .await
                .unwrap_err()
                .to_string()
                .contains("request stopped before effect entry")
        );
        let mut released = pending;
        released.revision += 1;
        released.pre_effect_abort_pending = false;
        released.state = NativeReservationState::Released;
        assert_eq!(reopened.native_record(REQUEST_ID), Some(&released));
        assert_eq!(
            server.await?,
            vec![status.clone(), abort, status.clone(), status]
        );
    }
    Ok(())
}

#[tokio::test]
async fn crash_pending_abort_after_cancel_ack_expiry_requires_exact_owner_ack() -> Result<()> {
    for owner_reason in ["owner drain", "deadline_elapsed"] {
        let mut fixture = Fixture::new()?;
        let (mut control, token) = fixture.dispatched()?;
        let digest = token.proof_digest();
        let nonce = token.proof_nonce_hex();
        control.prepare_native_abort_before_effect(token, STOP_REASON.to_string())?;
        let pending = control.bind_native_abort_owner(
            REQUEST_ID,
            NativeAbortOwnerAttempt {
                expected_revision: 4,
                cancel_reason: owner_reason.to_string(),
            },
        )?;
        drop(control);
        let status = fixture.status_request();
        let abort = fixture.abort_request(/*revision*/ 5, &nonce, owner_reason);
        let server = fixture.serve(vec![
            OwnerExchange {
                expected: status.clone(),
                response: Some(AgentdPayload::RunStatus {
                    run: Some(fixture.receipt(
                        AgentRunPhase::Indeterminate,
                        /*revision*/ 5,
                        &digest,
                        owner_reason,
                    )),
                }),
            },
            OwnerExchange {
                expected: abort.clone(),
                response: Some(AgentdPayload::RunCancellation(AgentRunCancellation {
                    disposition: AgentCancellationDisposition::CancelledBeforeEffect,
                    receipt: fixture.receipt(
                        AgentRunPhase::Cancelled,
                        /*revision*/ 6,
                        &digest,
                        owner_reason,
                    ),
                })),
            },
        ]);
        let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
        assert_eq!(reopened.native_record(REQUEST_ID), Some(&pending));
        assert!(
            fixture
                .resume(&mut reopened)
                .await
                .unwrap_err()
                .to_string()
                .contains("request stopped before effect entry")
        );
        let mut expected = pending;
        expected.revision += 2;
        expected.state = NativeReservationState::Released;
        expected.pre_effect_abort_pending = false;
        expected.pre_effect_abort_owner = Some(NativeAbortOwnerAttempt {
            expected_revision: 5,
            cancel_reason: owner_reason.to_string(),
        });
        assert_eq!(reopened.native_record(REQUEST_ID), Some(&expected));
        assert_eq!(server.await?, vec![status, abort]);
        drop(reopened);
        let replayed = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
        assert_eq!(replayed.native_record(REQUEST_ID), Some(&expected));
    }
    Ok(())
}

#[tokio::test]
async fn generic_indeterminate_owner_rejection_keeps_spent_proof_and_capacity() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let (mut control, token) = fixture.dispatched()?;
    let digest = token.proof_digest();
    let nonce = token.proof_nonce_hex();
    let pending = control.prepare_native_abort_before_effect(token, STOP_REASON.to_string())?;
    drop(control);
    let status = fixture.status_request();
    let abort = fixture.abort_request(/*revision*/ 5, &nonce, "owner drain");
    let mut exchanges = Vec::new();
    for _ in 0..2 {
        exchanges.push(OwnerExchange {
            expected: status.clone(),
            response: Some(AgentdPayload::RunStatus {
                run: Some(fixture.receipt(
                    AgentRunPhase::Indeterminate,
                    /*revision*/ 5,
                    &digest,
                    "owner drain",
                )),
            }),
        });
        exchanges.push(OwnerExchange {
            expected: abort.clone(),
            response: Some(AgentdPayload::Error {
                code: "invalid_transition".to_string(),
                message: "owner has no cancel-ack expiry provenance".to_string(),
            }),
        });
    }
    let server = fixture.serve(exchanges);
    let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
    assert!(fixture.resume(&mut reopened).await.is_err());
    let mut expected = pending;
    expected.revision += 1;
    expected.pre_effect_abort_owner = Some(NativeAbortOwnerAttempt {
        expected_revision: 5,
        cancel_reason: "owner drain".to_string(),
    });
    assert_eq!(reopened.native_record(REQUEST_ID), Some(&expected));
    let mut another = expected.request.clone();
    another.request_id = "other".to_string();
    assert_eq!(
        reopened.reserve_native(another, /*maximum_in_flight*/ 1),
        Err(codex_hepta_infer_core::durable_control::Error::CapacityExceeded)
    );
    assert_eq!(
        server.await?,
        vec![status.clone(), abort.clone(), status, abort]
    );
    drop(reopened);
    let replayed = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
    assert_eq!(replayed.native_record(REQUEST_ID), Some(&expected));
    Ok(())
}

#[tokio::test]
async fn owner_drain_race_rebinds_current_cas_and_preserves_the_owner_reason() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let (mut control, token) = fixture.dispatched()?;
    let digest = token.proof_digest();
    let nonce = token.proof_nonce_hex();
    let status = fixture.status_request();
    let first_abort = fixture.abort_request(/*revision*/ 3, &nonce, STOP_REASON);
    let next_abort = fixture.abort_request(/*revision*/ 4, &nonce, "owner drain");
    let exchanges = vec![
        OwnerExchange {
            expected: status.clone(),
            response: Some(AgentdPayload::RunStatus {
                run: Some(fixture.receipt(
                    AgentRunPhase::Dispatched,
                    /*revision*/ 3,
                    &digest,
                    STOP_REASON,
                )),
            }),
        },
        OwnerExchange {
            expected: first_abort.clone(),
            response: Some(AgentdPayload::Error {
                code: "stale_revision".to_string(),
                message: "drain won before abort".to_string(),
            }),
        },
        OwnerExchange {
            expected: status.clone(),
            response: Some(AgentdPayload::RunStatus {
                run: Some(fixture.receipt(
                    AgentRunPhase::Cancelling,
                    /*revision*/ 4,
                    &digest,
                    "owner drain",
                )),
            }),
        },
        OwnerExchange {
            expected: next_abort.clone(),
            response: Some(AgentdPayload::RunCancellation(AgentRunCancellation {
                disposition: AgentCancellationDisposition::CancelledBeforeEffect,
                receipt: fixture.receipt(
                    AgentRunPhase::Cancelled,
                    /*revision*/ 5,
                    &digest,
                    "owner drain",
                ),
            })),
        },
    ];
    let server = fixture.serve(exchanges);
    let owner = AgentdClient::new(
        fixture.driver.config.agentd_socket.clone(),
        fixture.driver.config.agent_id.clone(),
        WORKER_GENERATION,
    )?;
    BoundOwnerDispatch {
        owner: &owner,
        binding: Some(&fixture.owner),
    }
    .abort_before_effect(&mut control, token, STOP_REASON.to_string())
    .await?;
    let record = control
        .native_record(REQUEST_ID)
        .expect("completed compensation");
    assert_eq!(record.state, NativeReservationState::Released);
    assert_eq!(record.pre_dispatch_stop.as_deref(), Some(STOP_REASON));
    assert_eq!(
        record.pre_effect_abort_owner,
        Some(NativeAbortOwnerAttempt {
            expected_revision: 4,
            cancel_reason: "owner drain".to_string(),
        })
    );
    assert_eq!(
        server.await?,
        vec![status.clone(), first_abort, status, next_abort]
    );
    Ok(())
}

#[tokio::test]
async fn recovered_abort_rejects_mixed_owner_evidence_without_releasing_capacity() -> Result<()> {
    enum Mismatch {
        Generation,
        Nonce,
        Revision,
        Reason,
        Dispatch,
    }
    for mismatch in [
        Mismatch::Generation,
        Mismatch::Nonce,
        Mismatch::Revision,
        Mismatch::Reason,
        Mismatch::Dispatch,
    ] {
        let mut fixture = Fixture::new()?;
        let (mut control, token) = fixture.dispatched()?;
        let digest = token.proof_digest();
        control.prepare_native_abort_before_effect(token, STOP_REASON.to_string())?;
        let pending = control.bind_native_abort_owner(
            REQUEST_ID,
            NativeAbortOwnerAttempt {
                expected_revision: 3,
                cancel_reason: STOP_REASON.to_string(),
            },
        )?;
        drop(control);
        let mut receipt = fixture.receipt(
            AgentRunPhase::Cancelled,
            /*revision*/ 4,
            &digest,
            STOP_REASON,
        );
        match mismatch {
            Mismatch::Generation => receipt.generation = WORKER_GENERATION,
            Mismatch::Nonce => receipt.pre_effect_abort_digest = Some("d".repeat(/*n*/ 64)),
            Mismatch::Revision => receipt.revision += 1,
            Mismatch::Reason => receipt.cancel_reason = Some("different reason".to_string()),
            Mismatch::Dispatch => receipt.dispatch_binding_digest = Some("e".repeat(/*n*/ 64)),
        }
        let status = fixture.status_request();
        let server = fixture.serve(vec![OwnerExchange {
            expected: status.clone(),
            response: Some(AgentdPayload::RunStatus { run: Some(receipt) }),
        }]);
        let bytes = std::fs::metadata(&fixture.journal)?.len();
        let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
        assert!(fixture.resume(&mut reopened).await.is_err());
        assert_eq!(reopened.native_record(REQUEST_ID), Some(&pending));
        assert_eq!(std::fs::metadata(&fixture.journal)?.len(), bytes);
        assert_eq!(server.await?, vec![status]);
    }
    Ok(())
}

#[tokio::test]
async fn already_cancelled_predecessor_closes_without_an_abort_rpc_or_provider_request()
-> Result<()> {
    for reason in ["owner drain", "deadline_elapsed"] {
        let mut fixture = Fixture::new()?;
        let (mut control, token) = fixture.dispatched()?;
        let digest = token.proof_digest();
        let pending = control.prepare_native_abort_before_effect(token, STOP_REASON.to_string())?;
        drop(control);
        let mut receipt = fixture.receipt(
            AgentRunPhase::Cancelled,
            /*revision*/ 3,
            &digest,
            reason,
        );
        receipt.pre_effect_aborted = false;
        receipt.dispatch_binding_digest = None;
        receipt.pre_effect_abort_digest = None;
        let status = fixture.status_request();
        let server = fixture.serve(vec![OwnerExchange {
            expected: status.clone(),
            response: Some(AgentdPayload::RunStatus { run: Some(receipt) }),
        }]);
        let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
        assert!(
            fixture
                .resume(&mut reopened)
                .await
                .unwrap_err()
                .to_string()
                .contains("request stopped before effect entry")
        );
        let mut expected = pending;
        expected.revision += 1;
        expected.state = NativeReservationState::Released;
        expected.pre_effect_abort_pending = false;
        expected.pre_effect_abort_owner_predecessor = Some(NativeCancelledOwnerPredecessor {
            revision: 3,
            cancel_reason: reason.to_string(),
        });
        assert_eq!(reopened.native_record(REQUEST_ID), Some(&expected));
        assert_eq!(server.await?, vec![status]);
        drop(reopened);
        let replayed = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
        assert_eq!(replayed.native_record(REQUEST_ID), Some(&expected));
    }
    Ok(())
}

#[tokio::test]
async fn ordinary_cancelled_predecessor_requires_the_exact_undispatched_owner_evidence()
-> Result<()> {
    enum Mismatch {
        Generation,
        Nonce,
        Dispatch,
        Revision,
        AbortedWithoutAttempt,
    }
    for mismatch in [
        Mismatch::Generation,
        Mismatch::Nonce,
        Mismatch::Dispatch,
        Mismatch::Revision,
        Mismatch::AbortedWithoutAttempt,
    ] {
        let mut fixture = Fixture::new()?;
        let (mut control, token) = fixture.dispatched()?;
        let digest = token.proof_digest();
        let pending = control.prepare_native_abort_before_effect(token, STOP_REASON.to_string())?;
        drop(control);
        let mut receipt = fixture.receipt(
            AgentRunPhase::Cancelled,
            /*revision*/ 3,
            &digest,
            "owner drain",
        );
        receipt.pre_effect_aborted = false;
        receipt.dispatch_binding_digest = None;
        receipt.pre_effect_abort_digest = None;
        match mismatch {
            Mismatch::Generation => receipt.generation = WORKER_GENERATION,
            Mismatch::Nonce => receipt.pre_effect_abort_digest = Some(digest.clone()),
            Mismatch::Dispatch => {
                receipt.dispatch_binding_digest = Some(fixture.owner.dispatch_digest.clone())
            }
            Mismatch::Revision => receipt.revision += 1,
            Mismatch::AbortedWithoutAttempt => {
                receipt.pre_effect_aborted = true;
                receipt.pre_effect_abort_digest = Some(digest.clone());
                receipt.dispatch_binding_digest = Some(fixture.owner.dispatch_digest.clone());
            }
        }
        let status = fixture.status_request();
        let server = fixture.serve(vec![OwnerExchange {
            expected: status.clone(),
            response: Some(AgentdPayload::RunStatus { run: Some(receipt) }),
        }]);
        let bytes = std::fs::metadata(&fixture.journal)?.len();
        let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
        assert!(fixture.resume(&mut reopened).await.is_err());
        assert_eq!(reopened.native_record(REQUEST_ID), Some(&pending));
        assert_eq!(std::fs::metadata(&fixture.journal)?.len(), bytes);
        assert_eq!(server.await?, vec![status]);
    }
    Ok(())
}

#[tokio::test]
async fn recovered_dispatch_without_abort_intent_never_synthesizes_compensation() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let (control, token) = fixture.dispatched()?;
    drop(token);
    drop(control);
    let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8)?;
    let output = fixture.resume(&mut reopened).await?;
    assert_eq!(output.status, NativeRunStatus::Indeterminate);
    assert!(!output.terminal_observed);
    let record = reopened.native_record(REQUEST_ID).expect("held dispatch");
    assert_eq!(record.state, NativeReservationState::Indeterminate);
    assert!(!record.pre_effect_abort_pending);
    assert_eq!(record.pre_effect_abort_proof, None);
    let listener = fixture
        .listener
        .take()
        .expect("no owner requests")
        .into_std()?;
    assert_eq!(
        listener.accept().unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
    Ok(())
}
