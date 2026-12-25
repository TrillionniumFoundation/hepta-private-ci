use super::*;
use codex_hepta_contracts::VerifiedUseToken;

struct RejectClaim {
    preparations: usize,
    contacts: usize,
}

impl AuthorizedEffectDriver for RejectClaim {
    fn prepare_claim(
        &mut self,
        _token: &VerifiedUseToken,
    ) -> Result<(), AuthorizedEffectDriverError> {
        self.preparations += 1;
        Err(AuthorizedEffectDriverError::BeforeProviderContact)
    }

    fn dispatch(
        &mut self,
        _request: &AuthorizedEffectRequest<'_>,
    ) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        self.contacts += 1;
        panic!("rejected prepared claim cannot contact the provider");
    }
}

#[tokio::test]
async fn rejected_prepared_claim_keeps_durable_packet_and_no_contact_across_restart() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) =
        final_use(expected.clone(), "source-prepared-claim-reject");
    let mut driver = RejectClaim {
        preparations: 0,
        contacts: 0,
    };
    let result = store
        .execute_authorized_taskflow_effect_dispatch(
            &authority,
            &mut driver,
            AuthorizedEffectDispatchRequest {
                intent: &effect,
                wire_payload: EFFECT_PAYLOAD,
                fence: &owner,
                signed_grant: &signed,
                expected_binding: &expected,
                command_id: "source-prepared-claim",
                now_ms: 30,
            },
        )
        .await;
    assert!(matches!(
        result,
        Err(AuthorizedEffectError::Driver(
            AuthorizedEffectDriverError::BeforeProviderContact
        ))
    ));
    assert_eq!(driver.preparations, 1);
    assert_eq!(driver.contacts, 0);
    assert_eq!(authority.capacity().expect("consumed claim").used_nonces, 1);
    let durable = store
        .authorized_taskflow_effect_attempt(&effect.run_id, &effect.step_id, effect.attempt)
        .await
        .expect("durable claim barrier")
        .expect("attempt");
    assert_eq!(
        durable.provider_effect_key,
        Some(
            ProviderEffectKey::for_operation(
                &effect.destination_id,
                &effect.run_id,
                &effect.step_id,
            )
            .expect("source identity")
        )
    );
    assert_eq!(
        store
            .authorized_taskflow_effect_wire_payload(&durable)
            .await
            .expect("retained original bytes"),
        Some(EFFECT_PAYLOAD.to_vec())
    );
    let absence = store
        .read_settled_authorized_taskflow_effect_absence(
            &effect.run_id,
            &effect.step_id,
            effect.attempt,
        )
        .await
        .expect("settled local absence")
        .expect("no-contact receipt");
    assert_eq!(
        absence.final_outcome,
        Some(TaskFlowReconcileOutcome::Cancelled)
    );
    store.close().await;
    let cold = AutomationStore::open(&fixture.layout)
        .await
        .expect("cold owner");
    assert_eq!(
        cold.authorized_taskflow_effect_wire_payload(&durable)
            .await
            .expect("cold original bytes"),
        Some(EFFECT_PAYLOAD.to_vec())
    );
    assert_eq!(
        cold.read_settled_authorized_taskflow_effect_absence(
            &effect.run_id,
            &effect.step_id,
            effect.attempt,
        )
        .await
        .expect("cold no-contact history"),
        Some(absence)
    );
    assert!(
        cold.execute_authorized_taskflow_effect_dispatch(
            &authority,
            &mut driver,
            AuthorizedEffectDispatchRequest {
                intent: &effect,
                wire_payload: EFFECT_PAYLOAD,
                fence: &owner,
                signed_grant: &signed,
                expected_binding: &expected,
                command_id: "source-prepared-claim",
                now_ms: 31,
            },
        )
        .await
        .is_err()
    );
    assert_eq!(driver.preparations, 1);
    assert_eq!(driver.contacts, 0);
    assert_eq!(
        authority
            .capacity()
            .expect("same consumed claim")
            .used_nonces,
        1
    );
    cold.close().await;
}

#[tokio::test]
async fn source_async_packet_and_original_provider_key_survive_cold_open() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "source-async-packet");
    let adapter = RecordingProviderEffectAdapter::new(
        ProviderEffectDispatch::Unknown,
        ProviderEffectLookup::NotFound,
    );
    let mut driver = ProviderEffectTaskFlowDriver::new(effect.destination_id.clone(), adapter)
        .expect("registered scope");
    store
        .execute_authorized_taskflow_effect_dispatch_async(
            &authority,
            &mut driver,
            AuthorizedEffectDispatchRequest {
                intent: &effect,
                wire_payload: EFFECT_PAYLOAD,
                fence: &owner,
                signed_grant: &signed,
                expected_binding: &expected,
                command_id: "source-async-packet",
                now_ms: 30,
            },
        )
        .await
        .expect("uncertain provider contact retained");
    let pending = store
        .pending_authorized_taskflow_effects(8)
        .await
        .expect("pending packet");
    assert_eq!(pending.len(), 1);
    let logical_id = format!("taskflow:{}:{}", effect.run_id, effect.step_id);
    assert_eq!(
        pending[0].provider_effect_key,
        Some(
            ProviderEffectKey::for_logical_effect(&effect.destination_id, &logical_id,)
                .expect("original source provider identity")
        )
    );
    store.close().await;
    let cold = AutomationStore::open(&fixture.layout)
        .await
        .expect("cold owner");
    assert_eq!(
        cold.authorized_taskflow_effect_wire_payload(&pending[0])
            .await
            .expect("exact original packet"),
        Some(EFFECT_PAYLOAD.to_vec())
    );
    let mut forged = pending[0].clone();
    forged.grant_id.push_str("-substitution");
    assert!(matches!(
        cold.authorized_taskflow_effect_wire_payload(&forged).await,
        Err(AuthorizedEffectError::BindingMismatch)
    ));
    assert!(matches!(
        driver.lookup(&pending[0]).await,
        AuthorizedProviderEffectLookup::Unresolved
    ));
    assert_eq!(
        cold.pending_authorized_taskflow_effects(8)
            .await
            .expect("lookup cannot settle uncertainty"),
        pending
    );
    cold.close().await;
}
