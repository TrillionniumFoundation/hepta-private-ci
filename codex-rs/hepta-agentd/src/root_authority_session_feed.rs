//! Original Root observation and durable consumer barrier under one admission permit.

use super::LiveRoot;
use super::WriterCustody;
use crate::AgentdRootAuthorityError;
use crate::HOST_AUTHORITY_OBSERVATION_V2;
use crate::HostAuthorityObservationRequestV2;
use crate::HostAuthorityObservationResponseV2;
use crate::root_observation_cache::MAX_AGE_NS;
use crate::root_observation_cache::boottime_ns;
use crate::root_observation_stream::RootObservationStream;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseRevocations;
use std::sync::Arc;
use std::time::Duration;

// A queued blocking closure also drops the actual consumers before File even
// when its executor shuts down without ever starting the original CAS work.
struct ConsumerSyncJob {
    consumers: Vec<FinalUseAuthority>,
    head: FinalUseRevocations,
    writer_file: WriterCustody,
}
impl ConsumerSyncJob {
    fn run(self) -> Result<(), AgentdRootAuthorityError> {
        let _writer_file = self.writer_file;
        let consumers = self.consumers;
        let head = self.head;
        for owner in consumers {
            if owner
                .revocation_head()
                .map_err(|_| AgentdRootAuthorityError::Unavailable)?
                != head
            {
                owner
                    .update_revocations(head.clone())
                    .map_err(|_| AgentdRootAuthorityError::Unavailable)?;
            }
            if owner
                .revocation_head()
                .map_err(|_| AgentdRootAuthorityError::Unavailable)?
                != head
            {
                return Err(AgentdRootAuthorityError::Unavailable);
            }
        }
        Ok(())
    }
}
pub(super) async fn refresh(
    live: &Arc<LiveRoot>,
    stream: &RootObservationStream,
    writer_file: &WriterCustody,
) -> Result<(), AgentdRootAuthorityError> {
    let _serial = live
        .serial
        .acquire()
        .await
        .map_err(|_| AgentdRootAuthorityError::Unavailable)
        .inspect_err(|_error| {
            #[cfg(test)]
            eprintln!("ROOT_SESSION_DIAGNOSTIC phase=refresh-serial error={_error:?}");
        })?;
    // The test witness drops before this same serial permit on every failure.
    #[cfg(test)]
    let mut refresh_completion = super::tests::RefreshCompletion::new(&live.refresh_failed);
    let started = boottime_ns().inspect_err(|_error| {
        #[cfg(test)]
        eprintln!("ROOT_SESSION_DIAGNOSTIC phase=refresh-start-boottime error={_error:?}");
    })?;
    let observation: HostAuthorityObservationResponseV2 = stream
        .read(&HostAuthorityObservationRequestV2 {
            schema_version: 2,
            operation: HOST_AUTHORITY_OBSERVATION_V2.into(),
        })
        .await
        .inspect_err(|_error| {
            #[cfg(test)]
            eprintln!(
                "ROOT_SESSION_DIAGNOSTIC phase=refresh-stream started_ns={started} error={_error:?}"
            );
        })?;
    let ended = boottime_ns().inspect_err(|_error| {
        #[cfg(test)]
        eprintln!("ROOT_SESSION_DIAGNOSTIC phase=refresh-end-boottime error={_error:?}");
    })?;
    live.proof.matches_observation(&observation).inspect_err(|_error| {
        #[cfg(test)]
        eprintln!(
            "ROOT_SESSION_DIAGNOSTIC phase=refresh-proof started_ns={started} ended_ns={ended} error={_error:?}"
        );
    })?;
    let head = observation.revocations.clone();
    let changed = !live.cache.revocations_match(&head);
    if changed {
        live.cache.begin_update();
    }
    // Validate and stage the complete response while the public cache is
    // paused, then advance each original consumer before releasing the barrier.
    live.cache.accept(observation, started, ended).inspect_err(|_error| {
        #[cfg(test)]
        eprintln!(
            "ROOT_SESSION_DIAGNOSTIC phase=refresh-accept started_ns={started} ended_ns={ended} error={_error:?}"
        );
    })?;
    if changed {
        let consumers = live
            .consumers
            .lock()
            .map_err(|_| AgentdRootAuthorityError::Unavailable)
            .inspect_err(|_error| {
                #[cfg(test)]
                eprintln!("ROOT_SESSION_DIAGNOSTIC phase=refresh-consumers-lock error={_error:?}");
            })?
            .clone();
        synchronize_consumers(consumers, head, started, writer_file)
            .await
            .inspect_err(|_error| {
                #[cfg(test)]
                eprintln!(
                    "ROOT_SESSION_DIAGNOSTIC phase=refresh-consumer-sync started_ns={started} ended_ns={ended} error={_error:?}"
                );
            })?;
        live.cache.end_update();
    }
    live.current().inspect_err(|_error| {
        #[cfg(test)]
        eprintln!(
            "ROOT_SESSION_DIAGNOSTIC phase=refresh-final-current started_ns={started} ended_ns={ended} error={_error:?}"
        );
    })?;
    #[cfg(test)]
    refresh_completion.complete();
    Ok(())
}
pub(super) async fn synchronize_consumers(
    consumers: Vec<FinalUseAuthority>,
    head: FinalUseRevocations,
    started: u64,
    writer_file: &WriterCustody,
) -> Result<(), AgentdRootAuthorityError> {
    if consumers.is_empty() {
        return Ok(());
    }
    let elapsed = boottime_ns()?
        .checked_sub(started)
        .ok_or(AgentdRootAuthorityError::Unavailable)?;
    let remaining = MAX_AGE_NS
        .checked_sub(elapsed)
        .filter(|remaining| *remaining > 0)
        .ok_or(AgentdRootAuthorityError::Unavailable)?;
    let job = ConsumerSyncJob {
        consumers,
        head,
        writer_file: Arc::clone(writer_file),
    };
    let result = tokio::time::timeout(
        Duration::from_nanos(remaining),
        // Aborting/timing out this await cannot cancel an already running CAS.
        tokio::task::spawn_blocking(move || job.run()),
    )
    .await
    .map_err(|_| AgentdRootAuthorityError::Unavailable)?
    .map_err(|_| AgentdRootAuthorityError::Unavailable)?;
    result?;
    if boottime_ns()?
        .checked_sub(started)
        .is_none_or(|age| age > MAX_AGE_NS)
    {
        return Err(AgentdRootAuthorityError::Unavailable);
    }
    Ok(())
}
