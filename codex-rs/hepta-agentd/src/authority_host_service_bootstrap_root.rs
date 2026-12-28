//! Source-bound public bundle from actual original root state, not a template.
use super::*;
use codex_hepta_contracts::AuthorityClock;
use pretty_assertions::assert_eq;

pub(super) fn capture(
    config: &HostAuthorityServiceConfig,
    registration: &HostAuthorityRegistration,
) -> io::Result<crate::HostAuthorityPublicBootstrapV1> {
    let (clock, leases, issuer) = open_registered_issuer(config)?;
    let writer = config
        .writer
        .as_ref()
        .ok_or_else(|| io::Error::other("original writer missing"))?;
    let peer = codex_hepta_memory::CognitiveCheckpointPeerLifetime {
        uid: config.peer_uid,
        pid: registration.peer_pid,
        boot_id: registration.boot_id.clone(),
        process_start_ticks: registration.process_start_ticks,
    };
    let service = HostAuthorityService::from_registered_owner(
        issuer.clone(),
        clock.clone(),
        registration.registered_identity.identity()?,
    )?
    .with_registered_writer(writer.clone(), leases.verifier())?;
    let expected = service
        .writer
        .as_ref()
        .ok_or_else(|| io::Error::other("registered writer missing"))?
        .checkpoint_registration(&issuer, registration.publisher_epoch, peer.clone())?;
    writer.with_live(&leases.verifier(), |_| {
        let proof = issuer.retained_writer_authorization(writer)?;
        assert_eq!(
            proof,
            service
                .writer
                .as_ref()
                .ok_or_else(|| io::Error::other("registered writer missing"))?
                .proof
        );
        let head = codex_hepta_contracts::HostAuthorityFrontierStore::<
            codex_hepta_memory::CognitiveCheckpointHead,
        >::open(
            RootAuthorityDirectory::open(
                config
                    .checkpoint_state_dir
                    .as_ref()
                    .ok_or_else(|| io::Error::other("original checkpoint directory missing"))?,
            )
            .map_err(io::Error::other)?,
            "root-cognitive-checkpoint-v1".into(),
        )
        .map_err(io::Error::other)?
        .load("root-cognitive-checkpoint-v1")
        .map_err(io::Error::other)?;
        assert_eq!(head.writer_binding, expected.writer_binding);
        assert_eq!(head.peer_lifetime, expected.peer_lifetime);
        assert_eq!(head.owner_agent_id, expected.owner_agent_id);
        assert_eq!(head.publisher_epoch, expected.publisher_epoch);
        assert_eq!(
            head.phase,
            codex_hepta_memory::CognitiveCheckpointPhase::Current
        );
        assert!(head.counter > 0);
        let revocations = issuer.revocations()?;
        let read = |slot: &HostAuthorityConsumerConfig,
                    purpose: &str|
         -> io::Result<crate::HostAuthorityPublicConsumerV1> {
            let frontier = codex_hepta_contracts::HostAuthorityFrontierStore::<
                codex_hepta_contracts::FinalUseFrontier,
            >::open(
                RootAuthorityDirectory::open(&slot.state_dir).map_err(io::Error::other)?,
                slot.owner_id.clone(),
            )
            .map_err(io::Error::other)?
            .load(&slot.owner_id)
            .map_err(io::Error::other)?;
            Ok(crate::HostAuthorityPublicConsumerV1 {
                local_state_dir: config
                    .sockets
                    .observation
                    .parent()
                    .ok_or_else(|| io::Error::other("observation socket has no parent"))?
                    .join("consumer-local")
                    .join(purpose),
                owner_id: slot.owner_id.clone(),
                frontier,
            })
        };
        let slots = config
            .consumers
            .as_ref()
            .ok_or_else(|| io::Error::other("original consumers missing"))?;
        let stat = std::fs::read_to_string("/proc/self/stat")?;
        let start = stat
            .rsplit_once(") ")
            .ok_or_else(|| io::Error::other("invalid original process stat"))?
            .1
            .split_whitespace()
            .nth(/*n*/ 19)
            .ok_or_else(|| io::Error::other("missing process start ticks"))?
            .parse::<u64>()
            .map_err(io::Error::other)?;
        let bundle =
            crate::HostAuthorityPublicBootstrapV1 {
                schema_version: 1,
                operation: crate::HOST_AUTHORITY_BOOTSTRAP_V1.into(),
                root: codex_hepta_memory::CognitiveCheckpointPeerLifetime {
                    uid: 0,
                    pid: std::process::id(),
                    boot_id: registration.boot_id.clone(),
                    process_start_ticks: start,
                },
                consumer: peer,
                registered_identity: registration.registered_identity.clone(),
                issuer_key: issuer.trust_key()?.into(),
                revocations: revocations.clone(),
                writer: writer.clone(),
                writer_proof: proof,
                checkpoint: head,
                consumers: crate::HostAuthorityPublicConsumersV1 {
                    device: read(&slots.device, "device")?,
                    notes: read(&slots.notes, "notes")?,
                },
                sockets: crate::HostAuthorityFiveLanePathsV1 {
                    observation: config.sockets.observation.clone(),
                    issuer: config.sockets.issuer.clone(),
                    checkpoint: config.sockets.checkpoint.clone(),
                    device_frontier: config.sockets.device_frontier.clone().ok_or_else(|| {
                        io::Error::other("original device frontier socket missing")
                    })?,
                    notes_frontier: config.sockets.notes_frontier.clone().ok_or_else(|| {
                        io::Error::other("original notes frontier socket missing")
                    })?,
                },
            };
        assert_eq!(issuer.revocations()?, revocations);
        crate::authority_host_service::validate_observation_lease(
            &writer.authority_lease,
            &revocations,
            clock.now_unix_ms().map_err(std::io::Error::other)?,
        )?;
        Ok(bundle)
    })
}
