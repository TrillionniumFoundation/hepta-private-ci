//! Real owner tasks, durable signed registry files and raw numeric inference.

use codex_hepta_memory::CognitiveAccess;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;

#[path = "hcsn_pen_runtime_test_support.rs"]
mod support;
use support::MODEL;
use support::ROWS;
use support::load;
use support::publish;

#[tokio::test]
async fn pen_signed_cold_load_executes_raw_cells_and_source_revocation_destroys_handle() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let model = load(&fixture, &publication).await;
    assert_eq!(
        Digest32::of_bytes(MODEL),
        "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
            .parse()
            .expect("model SHA")
    );
    assert_eq!(
        Digest32::of_bytes(ROWS),
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10"
            .parse()
            .expect("raw rows SHA")
    );
    let mut maximum = 0.0_f32;
    for row in ROWS[12..].chunks_exact(61) {
        let points: [u8; 16] = row[2..18].try_into().expect("raw coordinates");
        let Reply::PenPhasePrediction(output) = fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points,
            })
            .await
            .expect("actual native phase evaluation")
        else {
            panic!("expected logits")
        };
        assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(output.artifact_id, publication.manifest.artifact_id);
        assert_eq!(output.input_digest, Digest32::of_bytes(&points));
        assert_eq!(
            (output.prediction.class(), output.prediction.spike_count),
            (row[18], u16::from_le_bytes([row[19], row[20]]))
        );
        for (actual, bytes) in output
            .prediction
            .logits
            .iter()
            .zip(row[21..].chunks_exact(4))
        {
            maximum =
                maximum.max((actual - f32::from_le_bytes(bytes.try_into().expect("f32"))).abs());
        }
    }
    println!("native owner raw rows=8 max_scalar_logit_abs={maximum}");
    assert!(maximum <= 0.003);
    let mut other = Fixture::new(WitnessMode::Writable).await;
    other.state.mark_app_server_ready().expect("other ready");
    let other_task = other.start();
    assert!(matches!(
        other
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model runtime owner"))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Ok(Reply::PenPhasePrediction(_))
    ));
    other.cancellation.cancel();
    other_task
        .await
        .expect("other join")
        .expect("other shutdown");
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    fixture
        .source
        .revoke_shared_experience(&access, &publication.source)
        .await
        .expect("real source revoke");
    assert!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await
            .is_err()
    );
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    assert!(fixture.handle.call(publication.request()).await.is_err());
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
