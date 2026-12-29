pub const NEXT:&str="run.int02.successor";
pub fn prior(event:Digest32,head:Digest32)->Digest32 {
    let mut b=b"fixture.hcsn.ack.v1\0".to_vec();
    b.extend_from_slice(event.as_array());
    b.extend_from_slice(head.as_array());
    Digest32::of_bytes(&b)
}
pub fn successor(agent:&AgentId,first:&AuthBusObjectiveIngress,event:Digest32,head:Digest32)
    ->Result<AuthBusObjectiveIngress> {
    let mut body=first.body.clone();
    body.runtime_body_digest=prior(event,head).to_string();
    body.run_id=NEXT.to_owned();
    let mut scope=b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(agent.as_str().as_bytes());
    let claims=SignedMessageClaims {
        issuer_id:StableId::new(ISSUER_ID)?,key_epoch:Generation::new(1)?,
        message_id:StableId::new("message.int02.successor")?,
        subject_id:StableId::new(agent.as_str())?,scope_digest:Digest32::of_bytes(&scope),
        payload_digest:Digest32::of_bytes(&serde_json::to_vec(&body)?),
        sequence:2,expires_at_ms:now_ms().expect("clock")+60_000,
    };
    let key=SigningKey::from_bytes(&[93; 32]);
    Ok(AuthBusObjectiveIngress {
        issuer_id:ISSUER_ID.into(),key_epoch:1,message_id:claims.message_id.to_string(),
        sequence:2,expires_at_ms:claims.expires_at_ms,
        signature_hex:hex(&key.sign(&claims.signing_bytes()).to_bytes()),body,
    })
}
