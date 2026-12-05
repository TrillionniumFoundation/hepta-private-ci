use super::*;

use std::sync::Mutex;

#[derive(Clone, Copy)]
enum OutputDecision {
    Allow,
    Drop,
    Error,
}

struct OutputLease {
    name: &'static str,
    decision: OutputDecision,
    events: Arc<Mutex<Vec<String>>>,
}

impl ModelProviderAttemptLease for OutputLease {
    fn authorize_output<'a>(
        &'a mut self,
        batch: ModelProviderOutputBatch,
    ) -> ModelProviderPolicyFuture<'a, ModelProviderOutputDecision> {
        self.events
            .lock()
            .expect("events lock")
            .push(format!("output:{}:{}", self.name, batch.sequence));
        let result = match self.decision {
            OutputDecision::Allow => Ok(ModelProviderOutputDecision::Allow),
            OutputDecision::Drop => Ok(ModelProviderOutputDecision::Drop {
                reason_code: self.name.to_owned(),
                message: "output withheld".to_owned(),
            }),
            OutputDecision::Error => {
                Err(ModelProviderPolicyError::new(self.name, "output rejected"))
            }
        };
        Box::pin(std::future::ready(result))
    }

    fn finish(
        self: Box<Self>,
        _terminal: ModelProviderTerminal,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        self.events
            .lock()
            .expect("events lock")
            .push(format!("finish:{}", self.name));
        Box::pin(std::future::ready(Ok(())))
    }
}

async fn authorize_composite(
    decision: OutputDecision,
) -> (
    Result<ModelProviderOutputDecision, ModelProviderPolicyError>,
    Vec<String>,
) {
    let events = Arc::new(Mutex::new(Vec::new()));
    let supervisor = LeaseSupervisor::new();
    for (name, decision) in [
        ("first", OutputDecision::Allow),
        ("second", decision),
        ("third", OutputDecision::Allow),
    ] {
        supervisor
            .add(Box::new(OutputLease {
                name,
                decision,
                events: Arc::clone(&events),
            }))
            .expect("add contributor lease");
    }
    let mut lease = Box::new(CompositeModelProviderAttemptLease { supervisor });
    let result = lease
        .authorize_output(ModelProviderOutputBatch {
            sequence: 1,
            event_sha256: super::super::binding::bytes_sha256(b"event").expect("event digest"),
            encoded_bytes: 5,
        })
        .await;
    lease
        .finish(ModelProviderTerminal::Indeterminate {
            reason_code: "output_fenced".to_owned(),
            partial_response_sha256: None,
        })
        .await
        .expect("every admitted lease must finish");
    let observed = events.lock().expect("events lock").clone();
    (result, observed)
}

#[tokio::test]
async fn composite_output_drop_reaches_all_contributors_and_is_not_erased() {
    let (result, events) = authorize_composite(OutputDecision::Drop).await;
    assert_eq!(
        result.expect("drop is an explicit decision"),
        ModelProviderOutputDecision::Drop {
            reason_code: "second".to_owned(),
            message: "output withheld".to_owned(),
        }
    );
    assert_eq!(
        events,
        [
            "output:first:1",
            "output:second:1",
            "output:third:1",
            "finish:first",
            "finish:second",
            "finish:third"
        ]
    );
}

#[tokio::test]
async fn composite_output_error_stops_release_and_finishes_every_lease() {
    let (result, events) = authorize_composite(OutputDecision::Error).await;
    assert_eq!(
        result
            .expect_err("contributor error must fail closed")
            .reason_code(),
        "second"
    );
    assert_eq!(
        events,
        [
            "output:first:1",
            "output:second:1",
            "finish:first",
            "finish:second",
            "finish:third"
        ]
    );
}
