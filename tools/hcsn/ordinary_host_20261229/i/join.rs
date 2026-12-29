    // The wire response alone is untrusted. Keep these identifiers local until
    // the original owner has verified both signatures and returned a fresh ack.
    let binding = prepared.binding();
    let candidate = Box::new(NativeObserverAttributionV1 {
        attempt_id: record.request.attempt_id.clone(),
        run_id: binding.observation.run_id.clone(),
        decision_record_id: binding.decision_record_id.clone(),
        decision_event_digest: binding.decision_event_digest,
        output_digest: binding.observation.output_digest,
        ledger_binding_digest: prepared.ledger_binding_digest(),
        outcome_record_id: signed.outcome.record_id.clone(),
        outcome_support_digest: signed.outcome.support_digest,
        outcome_payload_digest: signed.outcome_evidence.payload_digest,
        relation_payload_digest: signed.relation_evidence.payload_digest,
        observer_principal: signed.outcome.observer.principal_id.clone(),
        unit_profile_digest: signed.outcome.unit_profile_digest,
        terminality: signed.outcome.watermark.terminality,
    });
