//! The native three-right Root handoff through original Config admission.
//! The synchronous receive belongs in the launcher's original preflight; only
//! the following five-lane observation and consumer work is asynchronous.

use std::fs::File;
use std::os::fd::OwnedFd;
use std::os::unix::net::UnixDatagram;
use std::path::PathBuf;
use std::time::Duration;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdRootProductionInputs;
use crate::RootProductionWriterDescriptor;

/// A single received native purpose. There is no DTO/File constructor, Clone
/// or fallback to the older two-right purpose. The original writer description
/// is carried into every background bootstrap job before Config is installed.
pub struct AgentdRootWriterStartup {
    bootstrap: File,
    root_pidfd: OwnedFd,
    writer: RootProductionWriterDescriptor,
}

impl AgentdRootWriterStartup {
    /// Call in the original synchronous launcher preflight. The unchanged
    /// receive checks the real Root creator, pidfd, sealed memfd and three
    /// ordered rights before this value can exist.
    pub fn from_inherited_handoff(
        socket: UnixDatagram,
        timeout: Duration,
    ) -> Result<Self, AgentdError> {
        let (bootstrap, root_pidfd, writer) =
            crate::receive_root_production_writer_handoff(socket, timeout)?;
        Ok(Self {
            bootstrap,
            root_pidfd,
            writer,
        })
    }

    /// Consume this same purpose once. Full Config admission still follows
    /// the original five-lane barrier and active live-authority verification.
    /// No caller can substitute another File after the asynchronous work.
    pub async fn receive(
        self,
        expected: &AgentdIdentity,
        current_dir: PathBuf,
        timeout: Duration,
        lifetime: Duration,
    ) -> Result<(AgentdConfig, AgentdRootProductionInputs), AgentdError> {
        let Self {
            bootstrap,
            root_pidfd,
            writer,
        } = self;
        let inputs = crate::receive_root_production_inputs(
            bootstrap, root_pidfd, &writer, expected, timeout, lifetime,
        )
        .await?;
        let config = AgentdConfig::from_root_writer_handoff(&inputs, writer, current_dir)?;
        if config.identity() != expected {
            return Err(AgentdError::GenerationFenced(
                "Root startup admitted a different original writer identity".into(),
            ));
        }
        Ok((config, inputs))
    }
}
