use super::*;
use crate::final_use_authorizer::feature_issuer_test_support as issuer;
use crate::neuron_microbatch::NeuronFrozenFeatureV1;
use crate::neuron_microbatch::NeuronSnapshotIdentityV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn plan() -> issuer::Result<NeuronFeaturePlanV2> {
    let id = StableId::new;
    let d = |s: &str| Digest32::of_bytes(s.as_bytes());
    let generation = Generation::new(/*value*/ 1)?;
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis();
    let input = vec![1 << 24, -(1 << 23)];
    let snapshot = NeuronFrozenFeatureV1::freeze(
        NeuronSnapshotIdentityV1 {
            subject_id: id("subject")?,
            scope_digest: d("scope"),
            ndu_snapshot_digest: d("ndu"),
            generation,
            authority_epoch: 1,
            encoder_digest: d("encoder"),
            tokenizer_digest: d("source-tokenizer"),
            normalizer_digest: d("normalizer"),
            source_digest: d("source"),
        },
        input.clone(),
    )?;
    Ok(NeuronFeaturePlanV2::freeze(
        id("worker")?,
        Arc::new(snapshot),
        u64::try_from(now)? + 60_000,
        id("reservation")?,
        NeuronFeatureRequestV1 {
            request_id: id("request")?,
            generation,
            model_id: id("model")?,
            encoder_digest: d("encoder"),
            head_digest: d("head"),
            weights_digest: d("weights"),
            input_digest: d("input"),
            feature_vector_q24: input,
            expected_output_width: 2,
        },
        NeuronModelRuntimeTupleV1 {
            model_id: id("model")?,
            model_manifest_digest: d("manifest"),
            weights_digest: d("weights"),
            tokenizer_digest: d("model-tokenizer"),
            preprocessor_digest: d("preprocessor"),
            quantization_digest: d("q24"),
            runtime_digest: d("runtime"),
            device_digest: d("device"),
        },
    )?)
}

#[test]
fn complete_proposal_roundtrips_and_every_field_is_bound() -> issuer::Result<()> {
    let original = plan()?;
    let request = NeuronFeatureGrantRequestV2::from_plan(&original)?;
    let decoded: NeuronFeatureGrantRequestV2 =
        serde_json::from_slice(&serde_json::to_vec(&request)?)?;
    let rebuilt = decoded.validate()?;
    assert_eq!(rebuilt.digest(), original.digest());
    assert_eq!(rebuilt.final_use_binding(), original.final_use_binding());
    assert_eq!(rebuilt.request(), original.request());
    assert_eq!(rebuilt.runtime(), original.runtime());
    let value = serde_json::to_value(&request)?;
    for name in value["proposal"]
        .as_object()
        .ok_or("proposal must be an object")?
        .keys()
    {
        let mut changed = value.clone();
        let field = &mut changed["proposal"][name];
        match field {
            serde_json::Value::String(s) => s.push_str(".changed"),
            serde_json::Value::Number(n) => {
                *field = serde_json::json!(
                    n.as_u64()
                        .ok_or("proposal number must be an unsigned integer")?
                        + 1
                );
            }
            serde_json::Value::Array(a) => {
                let first = a.first_mut().ok_or("proposal array must not be empty")?;
                *first = serde_json::json!(
                    first
                        .as_i64()
                        .ok_or("proposal feature must be a signed integer")?
                        + 1
                );
            }
            _ => return Err("unexpected proposal field".into()),
        }
        if let Ok(altered) = serde_json::from_value::<NeuronFeatureGrantRequestV2>(changed) {
            assert!(altered.validate().is_err(), "unbound field {name}");
        }
    }
    let mut unknown = value;
    unknown["proposal"]["authority_granted"] = serde_json::json!(true);
    assert!(serde_json::from_value::<NeuronFeatureGrantRequestV2>(unknown).is_err());
    Ok(())
}

#[tokio::test]
async fn unix_acquisition_leaves_nonce_unclaimed_and_preserves_exact_binding() -> issuer::Result<()>
{
    let root = tempfile::tempdir()?;
    let (authorizer, listener) = issuer::endpoint(root.path()).await?;
    let plan = plan()?;
    let before = authorizer.authority.capacity()?;
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let acquired = authorizer.acquire_neuron_feature_v2(&plan).await?;
    assert_eq!(authorizer.authority.capacity()?, before);
    assert_eq!(acquired.signed().grant.binding, plan.final_use_binding());
    assert_eq!(
        server.await??,
        NeuronFeatureGrantRequestV2::from_plan(&plan)?
    );
    Ok(())
}

#[tokio::test]
async fn unsupported_denied_and_old_schema_never_fallback_or_claim() -> issuer::Result<()> {
    for mode in 0..3 {
        let root = tempfile::tempdir()?;
        let (authorizer, listener) = issuer::endpoint(root.path()).await?;
        let before = authorizer.authority.capacity()?;
        let server = tokio::spawn(issuer::serve_once(listener, move |request| {
            let mut response = issuer::response(request)?;
            response.result = match mode {
                0 => NeuronFeatureGrantOutcomeV2::Unsupported {
                    reason: "operation unavailable".into(),
                },
                1 => NeuronFeatureGrantOutcomeV2::Denied {
                    reason: "owner policy".into(),
                },
                _ => {
                    response.schema_version = 1;
                    response.result
                }
            };
            Ok(serde_json::to_value(response)?)
        }));
        let outcome = authorizer.acquire_neuron_feature_v2(&plan()?).await;
        match mode {
            0 => assert!(matches!(
                outcome,
                Err(NeuronFeatureGrantAcquisitionErrorV2::Unsupported(_))
            )),
            1 => assert!(matches!(
                outcome,
                Err(NeuronFeatureGrantAcquisitionErrorV2::Denied(_))
            )),
            _ => assert!(matches!(
                outcome,
                Err(NeuronFeatureGrantAcquisitionErrorV2::InvalidResponse)
            )),
        }
        assert_eq!(authorizer.authority.capacity()?, before);
        server.await??;
    }
    Ok(())
}

#[tokio::test]
async fn mismatched_grant_or_response_is_rejected_before_claim() -> issuer::Result<()> {
    for mode in 0..5 {
        let root = tempfile::tempdir()?;
        let (authorizer, listener) = issuer::endpoint(root.path()).await?;
        let before = authorizer.authority.capacity()?;
        let server = tokio::spawn(issuer::serve_once(listener, move |request| {
            let mut response = issuer::response(request)?;
            if let NeuronFeatureGrantOutcomeV2::Granted { grant } = &mut response.result {
                match mode {
                    0 => grant.grant.binding.destination_id = "provider:codex-app-server".into(),
                    1 => grant.grant.authority_epoch += 1,
                    2 => grant.grant.expires_at_unix_ms = request.proposal.deadline_unix_ms + 1,
                    3 => response.plan_digest[0] ^= 1,
                    _ => response.operation = "runtime.codex.turn_start".into(),
                }
            }
            Ok(serde_json::to_value(response)?)
        }));
        assert!(matches!(
            authorizer.acquire_neuron_feature_v2(&plan()?).await,
            Err(NeuronFeatureGrantAcquisitionErrorV2::InvalidResponse)
        ));
        assert_eq!(authorizer.authority.capacity()?, before);
        server.await??;
    }
    Ok(())
}
