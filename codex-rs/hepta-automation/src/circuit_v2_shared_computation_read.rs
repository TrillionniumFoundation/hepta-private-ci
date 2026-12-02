//! Bounded exact readback; row data is never deserialized into a ticket.

use super::*;

pub(super) async fn read_on(
    connection: &mut sqlx::SqliteConnection,
    owner: &AgentId,
    work: &Sha256Digest,
) -> Result<Option<CircuitSharedComputationRecordV2>, TaskFlowError> {
    let row = sqlx::query(
        "SELECT owner_agent_id, shared_work_digest, admission_digest, profile_digest,
                member_count, admitted_at_ms, response_digest, completed_at_ms,
                response_bytes IS NOT NULL AS response_present,
                CASE WHEN typeof(request_bytes) = 'blob' AND length(request_bytes) BETWEEN 1 AND 262144
                     THEN request_bytes END AS request_bytes,
                CASE WHEN typeof(response_bytes) = 'blob' AND length(response_bytes) BETWEEN 1 AND 262144
                     THEN response_bytes END AS response_bytes
         FROM circuit_v2_shared_computations WHERE owner_agent_id = ? AND shared_work_digest = ?",
    ).bind(owner.as_str()).bind(work.as_str()).fetch_optional(&mut *connection)
        .await.map_err(|_| TaskFlowError::Unavailable)?;
    let Some(row) = row else {
        return Ok(None);
    };
    let malformed = |_| corrupt("invalid shared computation column");
    let mut record = CircuitSharedComputationRecordV2 {
        owner_agent_id: AgentId::parse(
            row.try_get::<String, _>("owner_agent_id")
                .map_err(malformed)?,
        )
        .map_err(|_| corrupt("shared owner"))?,
        shared_work_digest: parse_digest(row.try_get("shared_work_digest").map_err(malformed)?)?,
        admission_digest: parse_digest(row.try_get("admission_digest").map_err(malformed)?)?,
        profile_digest: parse_digest(row.try_get("profile_digest").map_err(malformed)?)?,
        request_bytes: row.try_get("request_bytes").map_err(malformed)?,
        members: Vec::new(),
        admitted_at_ms: to_u64(row.try_get("admitted_at_ms").map_err(malformed)?)?,
        response_digest: row
            .try_get::<Option<String>, _>("response_digest")
            .map_err(malformed)?
            .map(parse_digest)
            .transpose()?,
        response_bytes: row.try_get("response_bytes").map_err(malformed)?,
        completed_at_ms: optional_u64(row.try_get("completed_at_ms").map_err(malformed)?)?,
    };
    let count = to_u32(row.try_get("member_count").map_err(malformed)?)? as usize;
    let present: bool = row.try_get("response_present").map_err(malformed)?;
    if &record.owner_agent_id != owner
        || &record.shared_work_digest != work
        || record.shared_work_digest != Sha256Digest::for_bytes(&record.request_bytes)
        || validate_shared_bytes(&record.request_bytes).is_err()
        || validate_digest(&record.profile_digest, "shared profile").is_err()
        || !(1..=MAX_CIRCUIT_SHARED_MEMBERS_V2).contains(&count)
        || present != record.response_bytes.is_some()
    {
        return Err(corrupt("shared request binding changed"));
    }
    match (
        &record.response_bytes,
        &record.response_digest,
        record.completed_at_ms,
    ) {
        (None, None, None) => {}
        (Some(bytes), Some(digest), Some(at))
            if at >= record.admitted_at_ms
                && validate_shared_bytes(bytes).is_ok()
                && *digest == Sha256Digest::for_bytes(bytes) => {}
        _ => return Err(corrupt("shared response changed")),
    }
    let rows = sqlx::query(
        "SELECT ordinal, run_id, activation_id, claimed_at_ms,
                CASE WHEN typeof(fence_bytes) = 'blob' AND length(fence_bytes) BETWEEN 1 AND 2048
                     THEN fence_bytes END AS fence_bytes
         FROM circuit_v2_shared_members WHERE owner_agent_id = ? AND shared_work_digest = ?
         ORDER BY ordinal LIMIT 33",
    )
    .bind(owner.as_str())
    .bind(work.as_str())
    .fetch_all(&mut *connection)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?;
    if rows.len() != count {
        return Err(corrupt("shared membership count changed"));
    }
    for (ordinal, row) in rows.iter().enumerate() {
        let actual = to_u32(row.try_get("ordinal").map_err(malformed)?)? as usize;
        let run_id: String = row.try_get("run_id").map_err(malformed)?;
        let activation_id = to_u32(row.try_get("activation_id").map_err(malformed)?)?;
        let claimed_at_ms = to_u64(row.try_get("claimed_at_ms").map_err(malformed)?)?;
        let bytes: Vec<u8> = row.try_get("fence_bytes").map_err(malformed)?;
        let (agent, id, epoch, generation, token): (String, String, u64, u64, String) =
            serde_json::from_slice(&bytes).map_err(|_| corrupt("shared fence decoding"))?;
        let fence = TaskFlowFence::new(
            AgentId::parse(agent).map_err(|_| corrupt("shared fence owner"))?,
            id,
            epoch,
            generation,
            token,
        )
        .map_err(|_| corrupt("shared fence fields"))?;
        let computation = super::super::read_on(&mut *connection, owner, &run_id, activation_id)
            .await?
            .ok_or_else(|| corrupt("shared member admission missing"))?;
        let expected_response = record
            .response_digest
            .as_ref()
            .map(|digest| member_response(work, ordinal, digest))
            .transpose()?;
        if actual != ordinal
            || claimed_at_ms > record.admitted_at_ms
            || fence.owner_agent_id != *owner
            || fence_bytes(&fence)? != bytes
            || computation.admitted_at_ms != record.admitted_at_ms
            || computation.profile_digest != Sha256Digest::for_bytes(MEMBER_PROFILE.as_bytes())
            || computation.request_bytes != member_request(work, ordinal)?
            || computation.response_bytes != expected_response
            || computation.completed_at_ms != record.completed_at_ms
        {
            return Err(corrupt("shared member binding changed"));
        }
        record.members.push(CircuitSharedComputationMemberRecordV2 {
            member: CircuitSharedComputationMemberV2 {
                run_id,
                activation_id,
                input_digest: computation.input_digest.clone(),
                fence,
            },
            claimed_at_ms,
            computation,
        });
    }
    if record.admission_digest
        != admission_digest(owner, &record.profile_digest, work, &record.members)?
    {
        return Err(corrupt("shared admission digest changed"));
    }
    Ok(Some(record))
}
