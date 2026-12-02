//! One transaction reserves every real member; one ticket retains the result.

use super::*;

impl AutomationStore {
    /// All members must be uncomputed and independently claimed under their
    /// current fences. Any existing single/group member rejects the whole new
    /// group. Commit errors are unknown; switch to readback, never redispatch.
    pub async fn admit_shared_circuit_computation_v2(
        &self,
        profile_digest: &Sha256Digest,
        request_bytes: &[u8],
        members: &[CircuitSharedComputationMemberV2],
        now_ms: u64,
    ) -> Result<CircuitSharedComputationAdmissionV2, TaskFlowError> {
        validate_digest(profile_digest, "shared profile")?;
        validate_shared_bytes(request_bytes)?;
        if !(1..=MAX_CIRCUIT_SHARED_MEMBERS_V2).contains(&members.len()) {
            return Err(invalid("shared member count"));
        }
        let now = to_i64(now_ms)?;
        let mut fences = Vec::with_capacity(members.len());
        for (ordinal, member) in members.iter().enumerate() {
            validate_identity(&member.run_id, member.activation_id)?;
            validate_digest(&member.input_digest, "shared member input")?;
            validate_circuit_fence(self, &member.fence)?;
            if members[..ordinal].iter().any(|prior| {
                prior.run_id == member.run_id && prior.activation_id == member.activation_id
            }) {
                return Err(invalid("duplicate shared member"));
            }
            let bytes = fence_bytes(&member.fence)?;
            if bytes.len() > 2048 {
                return Err(invalid("shared fence byte limit"));
            }
            fences.push(bytes);
        }
        let work = Sha256Digest::for_bytes(request_bytes);
        let mut tx = self
            .taskflow_pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        if let Some(record) = read::read_on(&mut tx, self.owner_agent_id(), &work).await? {
            if record.profile_digest != *profile_digest
                || record.request_bytes != request_bytes
                || !record.members.iter().map(|m| &m.member).eq(members)
            {
                return Err(TaskFlowError::Conflict(
                    "shared ordered request binding changed".into(),
                ));
            }
            tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
            return Ok(CircuitSharedComputationAdmissionV2::Existing(record));
        }
        let mut claims = Vec::with_capacity(members.len());
        for member in members {
            if super::super::read_on(
                &mut *tx,
                self.owner_agent_id(),
                &member.run_id,
                member.activation_id,
            )
            .await?
            .is_some()
            {
                return Err(TaskFlowError::Conflict(
                    "shared member already has a computation".into(),
                ));
            }
            claims.push(
                authorize_new_on(
                    self,
                    &mut tx,
                    &member.run_id,
                    member.activation_id,
                    &member.input_digest,
                    &member.fence,
                    now_ms,
                )
                .await?,
            );
        }
        // No INSERT before the complete ordered member set passes preflight.
        let profile = Sha256Digest::for_bytes(MEMBER_PROFILE.as_bytes());
        let mut records = Vec::with_capacity(members.len());
        for (ordinal, member) in members.iter().enumerate() {
            let computation = insert_new_on(
                self,
                &mut tx,
                &member.run_id,
                member.activation_id,
                &member.input_digest,
                &profile,
                &member_request(&work, ordinal)?,
                now,
            )
            .await?;
            records.push(CircuitSharedComputationMemberRecordV2 {
                member: member.clone(),
                claimed_at_ms: claims[ordinal],
                computation,
            });
        }
        let binding = admission_digest(self.owner_agent_id(), profile_digest, &work, &records)?;
        sqlx::query(
            "INSERT INTO circuit_v2_shared_computations
             (owner_agent_id, shared_work_digest, admission_digest, profile_digest,
              request_bytes, member_count, admitted_at_ms) VALUES (?, ?, ?, ?, ?, ?, ?)",
        )
        .bind(self.owner_agent_id().as_str())
        .bind(work.as_str())
        .bind(binding.as_str())
        .bind(profile_digest.as_str())
        .bind(request_bytes)
        .bind(members.len() as i64)
        .bind(now)
        .execute(&mut *tx)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        for (ordinal, record) in records.iter().enumerate() {
            sqlx::query(
                "INSERT INTO circuit_v2_shared_members
                 (owner_agent_id, shared_work_digest, ordinal, run_id, activation_id, fence_bytes, claimed_at_ms)
                 VALUES (?, ?, ?, ?, ?, ?, ?)",
            ).bind(self.owner_agent_id().as_str()).bind(work.as_str()).bind(ordinal as i64)
                .bind(&record.member.run_id).bind(i64::from(record.member.activation_id))
                .bind(&fences[ordinal]).bind(to_i64(record.claimed_at_ms)?)
                .execute(&mut *tx).await.map_err(|_| TaskFlowError::Unavailable)?;
        }
        let record = read::read_on(&mut tx, self.owner_agent_id(), &work)
            .await?
            .ok_or_else(|| corrupt("new shared admission missing"))?;
        tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
        Ok(CircuitSharedComputationAdmissionV2::New(
            CircuitSharedComputationTicketV2 { record },
        ))
    }

    /// Only the original New ticket can first append an observed result. Retain
    /// the ticket and exact bytes across an acknowledgement failure. This does
    /// not require live member leases and does not complete/adopt any member.
    pub async fn record_shared_circuit_computation_result_v2(
        &self,
        ticket: &CircuitSharedComputationTicketV2,
        response_bytes: &[u8],
        now_ms: u64,
    ) -> Result<CircuitSharedComputationRecordV2, TaskFlowError> {
        validate_shared_bytes(response_bytes)?;
        let original = &ticket.record;
        if &original.owner_agent_id != self.owner_agent_id() || now_ms < original.admitted_at_ms {
            return Err(TaskFlowError::Conflict(
                "shared result owner or time changed".into(),
            ));
        }
        let now = to_i64(now_ms)?;
        let mut tx = self
            .taskflow_pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let record = read::read_on(&mut tx, self.owner_agent_id(), &original.shared_work_digest)
            .await?
            .ok_or_else(|| TaskFlowError::Conflict("shared admission missing".into()))?;
        if record.admission_digest != original.admission_digest
            || record.admitted_at_ms != original.admitted_at_ms
            || record.request_bytes != original.request_bytes
        {
            return Err(TaskFlowError::Conflict(
                "shared result ticket binding changed".into(),
            ));
        }
        if let Some(existing) = &record.response_bytes {
            if existing.as_slice() != response_bytes {
                return Err(TaskFlowError::Conflict("shared result is immutable".into()));
            }
            tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
            return Ok(record);
        }
        let digest = Sha256Digest::for_bytes(response_bytes);
        let updated = sqlx::query(
            "UPDATE circuit_v2_shared_computations SET response_digest = ?, response_bytes = ?, completed_at_ms = ?
             WHERE owner_agent_id = ? AND shared_work_digest = ? AND admission_digest = ? AND response_bytes IS NULL",
        ).bind(digest.as_str()).bind(response_bytes).bind(now).bind(self.owner_agent_id().as_str())
            .bind(original.shared_work_digest.as_str()).bind(original.admission_digest.as_str())
            .execute(&mut *tx).await.map_err(|_| TaskFlowError::Unavailable)?;
        if updated.rows_affected() != 1 {
            return Err(TaskFlowError::Conflict("shared result changed".into()));
        }
        for (ordinal, member) in record.members.iter().enumerate() {
            let bytes = member_response(&record.shared_work_digest, ordinal, &digest)?;
            let updated = sqlx::query(
                "UPDATE circuit_v2_computations SET response_bytes = ?, response_digest = ?, completed_at_ms = ?
                 WHERE owner_agent_id = ? AND run_id = ? AND activation_id = ?
                   AND request_digest = ? AND response_bytes IS NULL",
            ).bind(&bytes).bind(Sha256Digest::for_bytes(&bytes).as_str()).bind(now)
                .bind(self.owner_agent_id().as_str()).bind(&member.member.run_id)
                .bind(i64::from(member.member.activation_id)).bind(member.computation.request_digest.as_str())
                .execute(&mut *tx).await.map_err(|_| TaskFlowError::Unavailable)?;
            if updated.rows_affected() != 1 {
                return Err(TaskFlowError::Conflict(
                    "shared member result changed".into(),
                ));
            }
        }
        let completed = read::read_on(&mut tx, self.owner_agent_id(), &record.shared_work_digest)
            .await?
            .ok_or_else(|| corrupt("shared result missing"))?;
        tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
        Ok(completed)
    }
}
