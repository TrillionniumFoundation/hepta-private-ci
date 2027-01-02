//! Normal two-target coordination with explicit owned issuer/application fixtures.
//! This does not qualify the Root/Core producer or real Session deployment.
use super::*;
use crate::AgentdDesktopObjectiveConfig;
use codex_hepta_memory::CALCULATOR_EVALUATE_TOPIC_V1;
use codex_hepta_memory::CalculatorOperator;
use codex_hepta_memory::CalculatorPrivateChannel;
use codex_hepta_memory::CalculatorRecoveryChannel;
use codex_hepta_memory::CalculatorTargetIdentity;
use codex_hepta_memory::CalculatorValueState;
use codex_hepta_memory::ProductionCalculatorTarget;
use codex_hepta_memory::calculator_operation_intent;
use codex_hepta_objective::DesktopThreadAction;
use codex_hepta_objective::DesktopThreadSourceContext;
use codex_hepta_objective::desktop_thread_admission_profile_json_v1;
use codex_hepta_objective::desktop_thread_source_json_v1;
use pretty_assertions::assert_eq;

struct CalculatorReadback {
    target: CalculatorTargetIdentity,
    observations: AtomicUsize,
    receipt: Mutex<Option<Value>>,
}

impl CalculatorRecoveryChannel for CalculatorReadback {
    fn exchange(&self, bytes: &[u8]) -> Result<Vec<u8>, String> {
        let request: Value = serde_json::from_slice(bytes).map_err(|error| error.to_string())?;
        assert_eq!(
            request["target"],
            serde_json::to_value(&self.target).map_err(|error| error.to_string())?
        );
        let response = if request["action"] == "observe" {
            self.observations.fetch_add(/*val*/ 1, Ordering::SeqCst);
            self.receipt
                .lock()
                .map_err(|_| "Calculator fixture receipt mutex poisoned".to_string())?
                .clone()
                .ok_or("Calculator fixture has no receipt")?
        } else {
            assert_eq!(request["action"], "acknowledge");
            json!({"schema_version":1,"action":"acknowledged","target":self.target,
                "operation_id":request["operation_id"],"payload_sha256":request["payload_sha256"],
                "receipt_sha256":request["receipt_sha256"],"status":"retired"})
        };
        serde_json::to_vec(&response).map_err(|error| error.to_string())
    }
}

struct CalculatorApplication {
    target: CalculatorTargetIdentity,
    effects: AtomicUsize,
    lose_reply: AtomicBool,
    readback: Arc<CalculatorReadback>,
}

impl CalculatorPrivateChannel for CalculatorApplication {
    fn exchange(&self, bytes: &[u8]) -> Result<Vec<u8>, String> {
        let request: Value = serde_json::from_slice(bytes).map_err(|error| error.to_string())?;
        assert_eq!(request["action"], "evaluate");
        assert_eq!(
            request["target"],
            serde_json::to_value(&self.target).map_err(|error| error.to_string())?
        );
        assert_eq!(request["expected_revision"], 0);
        assert_eq!(request["left"], "2");
        assert_eq!(request["operator"], "add");
        assert_eq!(request["right"], "3");
        self.effects.fetch_add(/*val*/ 1, Ordering::SeqCst);
        let value = CalculatorValueState {
            left: "2".into(),
            operator: Some(CalculatorOperator::Add),
            right: "3".into(),
            result: "5".into(),
        };
        let receipt = json!({"schema_version":1,"target":self.target,
            "operation_id":request["operation_id"],"payload_sha256":Sha256Digest::for_bytes(bytes).as_str(),
            "result":{"status":"applied","previous_revision":0,"revision":1,
                "state":value,"state_sha256":value.digest()?.as_str()}});
        *self
            .readback
            .receipt
            .lock()
            .map_err(|_| "Calculator fixture receipt mutex poisoned".to_string())? =
            Some(receipt.clone());
        if self.lose_reply.swap(/*val*/ false, Ordering::SeqCst) {
            return Err("fixture lost Calculator reply".into());
        }
        serde_json::to_vec(&receipt).map_err(|error| error.to_string())
    }

    fn invalidate(&self) {}

    fn recovery_handle(&self) -> Arc<dyn CalculatorRecoveryChannel> {
        self.readback.clone()
    }
}

#[tokio::test]
async fn desktop_signed_targets_use_original_operation_and_do_not_reenter()
-> Result<(), Box<dyn Error>> {
    desktop_roundtrip(/*lose_reply*/ false).await
}

#[tokio::test]
async fn desktop_unknown_readback_recovers_both_targets_without_effect_reentry()
-> Result<(), Box<dyn Error>> {
    desktop_roundtrip(/*lose_reply*/ true).await
}

async fn desktop_roundtrip(lose_reply: bool) -> Result<(), Box<dyn Error>> {
    for action in [
        DesktopThreadAction::NotesReplace,
        DesktopThreadAction::CalculatorEvaluate,
    ] {
        let NotesHostFixture {
            directory: _directory,
            config,
            host,
            final_use,
            issuer,
            ..
        } = notes_host_fixture().await?;
        let notes_target = NotesTargetIdentity {
            session_instance: "1".repeat(/*n*/ 32),
            task_id: 1,
            incarnation: "2".repeat(/*n*/ 32),
        };
        let calculator_target = CalculatorTargetIdentity {
            session_instance: notes_target.session_instance.clone(),
            task_id: 2,
            incarnation: "3".repeat(/*n*/ 32),
        };
        let notes = Arc::new(Application {
            target: notes_target.clone(),
            effects: AtomicUsize::new(/*v*/ 0),
            observations: AtomicUsize::new(/*v*/ 0),
            lose_reply: AtomicBool::new(lose_reply),
            receipt: Mutex::new(/*t*/ None),
        });
        let calculator = Arc::new(CalculatorApplication {
            target: calculator_target.clone(),
            effects: AtomicUsize::new(/*v*/ 0),
            lose_reply: AtomicBool::new(lose_reply),
            readback: Arc::new(CalculatorReadback {
                target: calculator_target.clone(),
                observations: AtomicUsize::new(/*v*/ 0),
                receipt: Mutex::new(/*t*/ None),
            }),
        });
        let host = Arc::new(
            host.attach_target(
                final_use.clone(),
                Arc::new(ProductionNotesTarget::new(
                    notes_target.clone(),
                    notes.clone(),
                )?),
                issuer.clone(),
            )?
            .attach_additional_target(
                final_use,
                Arc::new(ProductionCalculatorTarget::new(
                    calculator_target.clone(),
                    calculator.clone(),
                )?),
            )?,
        );
        let principal = Digest32::of_bytes(b"desktop-normal-objective-test-principal");
        let profile_json = desktop_thread_admission_profile_json_v1(
            "desktop-normal-objective-test-principal",
            principal,
            "notes-objective-test-issuer",
        )?;
        let profile_digest = decode_admission_profile_json_v1(profile_json.as_bytes())?.digest()?;
        let mut config = config
            .with_production_writer_host(host.clone())?
            .with_desktop_objective(AgentdDesktopObjectiveConfig {
                profile_digest,
                notes: notes_target.clone(),
                calculator: calculator_target.clone(),
            })?;
        assert!(config.take_production_operations().is_none());
        let desktop = config
            .desktop_objective()
            .ok_or("fixture Desktop objective missing")?;
        desktop.validate_host(&host)?;
        let configured_host = config
            .production_writer_host()
            .ok_or("fixture production writer missing")?;
        assert!(Arc::ptr_eq(&host, &configured_host));
        let (identity, registry, _lock) = config.into_parts();
        registry.compare_and_transition(
            &identity.agent_id,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )?;
        let state = AgentdState::new_with_intuition_profile(
            identity,
            registry,
            /*event_capacity*/ 16,
            crate::intuition_policy_serving::ServingProfile::Production,
        )?;
        state.refresh_generation()?;
        state.attach_cognitive_store(
            host.cognitive_runtime()
                .available_store()
                .ok_or("fixture cognitive store missing")?
                .clone(),
        )?;
        state.attach_production_operations(configured_host)?;
        state.mark_runtime_prerequisites_ready()?;
        state.mark_app_server_ready()?;
        fs::set_permissions(
            &state.identity().home_root,
            fs::Permissions::from_mode(/*mode*/ 0o700),
        )?;
        let key = SigningKey::from_bytes(&[67; 32]);
        attach_test_trust(&state, &key).await?;
        let profile_file = state
            .identity()
            .home_root
            .join("desktop-objective-test-profile.json");
        fs::write(&profile_file, profile_json)?;
        fs::set_permissions(&profile_file, fs::Permissions::from_mode(/*mode*/ 0o600))?;
        state
            .desktop_objective
            .set(desktop)
            .map_err(|_| "Desktop fixture already configured")?;
        let runtime =
            crate::objective_runtime::ObjectiveRuntimeHost::open(state.identity(), &profile_file)?;
        let run_id = "desktop-original-call-1";
        let subject = StableId::new(state.identity().agent_id.as_str())?;
        let generation = Generation::new(/*value*/ 1)?;
        let (operation, topic, payload) = match action {
            DesktopThreadAction::NotesReplace => {
                let payload = serde_json::to_string(
                    &json!({"schema_version":1,"action":"replace_note",
                    "operation_id":run_id,"destination_id":notes_target.destination_id(),
                    "target":notes_target,"expected_revision":0,"text":"正常原始内容，不重新执行"}),
                )?;
                (
                    notes_operation_intent(&notes_target, &payload, subject, generation)?,
                    NOTES_REPLACE_TOPIC_V1,
                    payload,
                )
            }
            DesktopThreadAction::CalculatorEvaluate => {
                let payload = serde_json::to_string(
                    &json!({"schema_version":1,"action":"evaluate",
                    "operation_id":run_id,"destination_id":calculator_target.destination_id(),
                    "target":calculator_target,"expected_revision":0,"left":"2","operator":"add","right":"3"}),
                )?;
                (
                    calculator_operation_intent(&calculator_target, &payload, subject, generation)?,
                    CALCULATOR_EVALUATE_TOPIC_V1,
                    payload,
                )
            }
        };
        let source_digest = operation.semantic_digest();
        host.writer()
            .prepare_operation(operation, topic, payload)
            .await?;
        let now_ms = crate::authbus_ingress::now_ms()?;
        let observed_at = timestamp(now_ms);
        let deadline = timestamp(now_ms + 60_000);
        let source = desktop_thread_source_json_v1(
            action,
            DesktopThreadSourceContext {
                original_call_id: run_id,
                source_digest,
                principal_scope_digest: principal,
                locale: "zh-CN",
                observed_at: &observed_at,
                deadline: &deadline,
            },
        )?;
        let digest = Digest32::of_bytes(b"explicit-desktop-test-runtime").to_string();
        let mut ingress = AuthBusObjectiveIngress {
            issuer_id: "notes-objective-test-issuer".into(),
            key_epoch: 1,
            message_id: "desktop-test-message-1".into(),
            sequence: 1,
            expires_at_ms: now_ms + 120_000,
            signature_hex: String::new(),
            body: AuthBusObjectiveBody {
                spawn_generation: 1,
                run_id: run_id.into(),
                objective_revision: 1,
                source_envelope_json: source,
                runtime_body_digest: digest.clone(),
                preference_state_digest: digest.clone(),
                model_tuple_digest: digest.clone(),
                prompt_registry_digest: digest.clone(),
                artifact_set_digest: digest,
                authority_epoch: 13,
                frozen_credit_v1: None,
            },
        };
        let claims = crate::authbus_objective_claims(state.identity(), &ingress)?;
        ingress.signature_hex = key
            .sign(&claims.signing_bytes())
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        assert!(matches!(
            runtime
                .submit(&state, ingress.clone(), /*current_generation*/ 2)
                .await?,
            crate::objective_runtime::ObjectiveStartResult::Admitted(_)
        ));
        runtime.reconcile_notes(&state).await?;
        assert_eq!(
            host.writer().status(run_id).await?,
            LocalOutcomeState::Committed
        );
        let response = state
            .response(
                /*request_id*/ 10,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunStatus {
                    run_id: run_id.into(),
                },
            )
            .await?;
        let crate::AgentdPayload::RunStatus { run: Some(run) } = response.payload else {
            return Err("missing original Desktop run".into());
        };
        assert_eq!(run.phase, crate::AgentRunPhase::Succeeded);
        assert!(run.terminal_observed);
        runtime
            .submit(&state, ingress, /*current_generation*/ 2)
            .await?;
        runtime.reconcile_notes(&state).await?;
        let (notes_effects, calculator_effects, observations) = match action {
            DesktopThreadAction::NotesReplace => (1, 0, notes.observations.load(Ordering::SeqCst)),
            DesktopThreadAction::CalculatorEvaluate => (
                0,
                1,
                calculator.readback.observations.load(Ordering::SeqCst),
            ),
        };
        assert_eq!(notes.effects.load(Ordering::SeqCst), notes_effects);
        assert_eq!(
            calculator.effects.load(Ordering::SeqCst),
            calculator_effects
        );
        assert_eq!(issuer.requests.load(Ordering::SeqCst), 1);
        if lose_reply {
            assert!(observations > 0);
        }
    }
    Ok(())
}
