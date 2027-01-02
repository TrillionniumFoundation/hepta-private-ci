//! A read-only serving turn borrowed from the actual fenced owner.
//! No listener, launcher, writer credential, publication or ACK is created here.

use std::os::fd::OwnedFd;
use std::os::unix::net::UnixStream;

use crate::ArtifactOwnerHostError;
use crate::ArtifactOwnerReadErrorV1 as Error;
use crate::ArtifactReadLocalProgramV1;
use crate::ArtifactReadSessionPolicyV1;
use crate::LearningArtifactOwnerService;
use crate::VerifiedCurrentRegistryViewV1;
use crate::owner_host::read_channel::OwnerReadFile;
use crate::owner_host::read_channel::ReadConnection;
use crate::owner_host::read_channel::wire;
use crate::owner_host::read_channel::wire::ProvenanceRow;
use crate::owner_host::read_channel::wire::ReadHeader;
use crate::owner_host::read_channel::wire::ReadRequest;
use crate::owner_host::read_channel::wire::Ready;

struct OpenRead {
    header: ReadHeader,
    rows: Vec<ProvenanceRow>,
    file: OwnerReadFile,
    send_rows: bool,
}

impl LearningArtifactOwnerService {
    /// Serve one physical CURRENT or one exact payload acquisition to a launcher
    /// selected process. The shared borrow retains this owner throughout I/O.
    /// The installed policy is not accepted from the request. The caller must
    /// preserve the original descriptors and registration, without forwarding
    /// the connection. Kernel credentials/pidfd do not prove remote exec stability.
    pub fn serve_root_read_session(
        &self,
        stream: UnixStream,
        consumer_pidfd: OwnedFd,
        program: ArtifactReadLocalProgramV1,
        policy: ArtifactReadSessionPolicyV1,
        clock: &mut impl FnMut() -> Option<u64>,
    ) -> Result<(), Error> {
        let mut connection = ReadConnection::new(
            stream,
            consumer_pidfd,
            &policy.owner,
            &policy.consumer,
            &program,
            &policy,
        )?;
        if !self.host.requires_complete_provenance()
            || self.storage_binding != policy.storage_binding
        {
            return Err(Error::PeerDenied);
        }
        let mut last = self.last_now;
        let mut opened = None;
        connection.exchange(|request| {
            // Validate the purpose before reading any payload. Neither path,
            // storage root, signing actor nor time is caller selectable.
            match &request {
                ReadRequest::Current { binding, trust }
                    if *binding == policy.storage_binding.to_string()
                        && *trust == policy.owner_trust_digest.to_string() => {}
                ReadRequest::Payload { artifact, .. }
                    if policy
                        .payload_allowlist
                        .contains(&wire::parse_artifact(artifact)?) => {}
                _ => return Err(Error::InvalidProtocol),
            }
            let now = checked_time(clock, &mut last)?;
            let view = self.read_channel_current(&policy, now)?;
            let (header, rows) = ReadHeader::project(&view)?;
            let (file, send_rows) = match request {
                ReadRequest::Current { .. } => (self.host.open_read_channel_snapshot(&view)?, true),
                ReadRequest::Payload { expected, artifact } => {
                    if expected != header {
                        return Err(Error::InvalidProtocol);
                    }
                    let artifact = wire::parse_artifact(&artifact)?;
                    (
                        self.host.open_read_channel_payload(&view, &artifact)?,
                        false,
                    )
                }
                _ => return Err(Error::InvalidProtocol),
            };
            let response = wire::encode(&header)?;
            opened = Some(OpenRead {
                header,
                rows,
                file,
                send_rows,
            });
            Ok(response)
        })?;
        let opened = opened.ok_or(Error::InvalidProtocol)?;
        if opened.send_rows {
            for (index, row) in opened.rows.iter().enumerate() {
                connection.exchange(|request| match request {
                    ReadRequest::Provenance { index: requested } if requested == index => {
                        wire::encode(row)
                    }
                    _ => Err(Error::InvalidProtocol),
                })?;
            }
        }
        let header_digest = opened.header.digest()?;
        let file = opened.file.into_file()?;
        connection.exchange(|request| {
            if !matches!(request, ReadRequest::Finish { header_digest: ref digest }
                if *digest == header_digest)
            {
                return Err(Error::InvalidProtocol);
            }
            // Revalidate after all bounded metadata and payload I/O. This is a
            // fresh physical chain discovery, not the cached revalidate method.
            let current = self.read_channel_current(&policy, checked_time(clock, &mut last)?)?;
            let (header, rows) = ReadHeader::project(&current)?;
            if header != opened.header || rows != opened.rows {
                return Err(Error::Owner(ArtifactOwnerHostError::CurrentHeadConflict));
            }
            let now = checked_time(clock, &mut last)?;
            current.revalidate_at(now)?;
            self.host.require_read_channel_writer(now)?;
            wire::encode(&Ready {
                header_digest: header_digest.clone(),
            })
        })?;
        // The descriptor remains O_RDONLY and private-owner validated. A send
        // error may occur after delivery; it is never a publication receipt.
        connection.send_file(file)
    }

    fn read_channel_current(
        &self,
        policy: &ArtifactReadSessionPolicyV1,
        now: u64,
    ) -> Result<VerifiedCurrentRegistryViewV1, Error> {
        self.host.require_read_channel_writer(now)?;
        self.host
            .require_read_channel_frontier(&self.withdrawal_registry, self.storage_binding)?;
        let view = self.current_registry_view(now)?;
        // This second check preserves the service's complete in-memory head,
        // storage binding, recovery fence and monotonic owner time as well.
        self.revalidate_current_registry_view(&view, now)?;
        if view.trust_digest() != policy.owner_trust_digest
            || view.receipt().binding != policy.storage_binding
        {
            return Err(Error::PeerDenied);
        }
        view.complete_read_provenance()?;
        self.host
            .require_read_channel_frontier(&self.withdrawal_registry, self.storage_binding)?;
        Ok(view)
    }
}

fn checked_time(clock: &mut impl FnMut() -> Option<u64>, last: &mut u64) -> Result<u64, Error> {
    let now = clock().ok_or(Error::ClockUnavailable)?;
    if now < *last {
        return Err(Error::NonMonotonicTime);
    }
    *last = now;
    Ok(now)
}
