//! Normal authorized prediction through actual owners and durable claim reopen.
//! All issuer credentials are explicit test material, not deployed authority.

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::Fixture;
use super::id;
use super::now_ms;
use super::resign;

#[tokio::test]
async fn recipient_consumes_original_prediction_and_reopen_retains_single_claim() {
    let f = Fixture::new().await;
    let before = f.ledger_bytes_before.clone();
    let sensor = id("native-qualified-state");
    let action = id("read");
    let mut request = f.request.clone();
    request.relation.binding.final_use_binding = request
        .relation
        .binding
        .prediction_final_use_binding(&sensor, &action);
    resign(&f, &mut request);
    let binding = request.relation.binding.final_use_binding.clone();
    let admitted = f
        .prepare(request)
        .await
        .expect("original recipient admission");
    let (snapshot, payload) = f.files();
    let mut preview = admitted
        .load_preview(snapshot, payload, &f.host_b, &f.policy, &f.a, &f.owner)
        .await
        .expect("load original owner bytes");
    let expected = preview
        .predict(&f.host_b, &f.policy, &f.a, &f.owner, &sensor, &action)
        .await
        .expect("normal read-only reference");

    let key = SigningKey::from_bytes(&[151; 32]);
    let directory = f.root.path().join("recipient-final-use");
    let head = FinalUseRevocations {
        authority_epoch: 1,
        revision: 1,
        revoked_grant_ids: Default::default(),
    };
    let authority = FinalUseAuthority::open_state_dir(
        &directory,
        "qualified-recipient-issuer".into(),
        key.verifying_key().to_bytes(),
        head.clone(),
    )
    .expect("fresh test authority store");
    let now = now_ms();
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "qualified-recipient-issuer".into(),
        authority_epoch: 1,
        grant_id: "qualified-prediction-use".into(),
        nonce: [71; 32],
        binding: binding.clone(),
        not_before_unix_ms: now - 1_000,
        expires_at_unix_ms: now + 60_000,
    };
    let signature = key
        .sign(&grant.signing_bytes().expect("original grant bytes"))
        .to_bytes()
        .to_vec();
    let signed = SignedFinalUseGrant { grant, signature };
    let token = authority.claim(&signed, &binding).expect("original claim");
    let actual = preview
        .consume_prediction(
            &f.host_b, &f.policy, &f.a, &f.owner, &sensor, &action, &authority, token,
        )
        .await
        .expect("bounded real prediction under the original effect guard");
    assert_eq!(actual, expected);
    assert_eq!(authority.capacity().expect("claim count").used_nonces, 1);
    let frontier = authority.frontier().expect("durable claim frontier");
    drop(authority);

    let reopened = FinalUseAuthority::open_state_dir(
        &directory,
        "qualified-recipient-issuer".into(),
        key.verifying_key().to_bytes(),
        head,
    )
    .expect("reopen original owner");
    assert_eq!(reopened.frontier().expect("recovered frontier"), frontier);
    assert_eq!(
        reopened.claim(&signed, &binding).err(),
        Some(FinalUseError::AlreadyClaimed)
    );
    assert_eq!(reopened.capacity().expect("recovered count").used_nonces, 1);
    drop(reopened);
    drop(preview);
    assert_eq!(f.into_ledger_bytes(), before);
}
