//! Exact physical-spec digests for independent final-use grant issuers.
//! No function in this module issues a grant or substitutes an audit witness.

use crate::AdoptSpec;
use crate::AgentCommand;
use crate::MatrixAdoptSpec;
use crate::MatrixSpawnSpec;
use crate::ProcessDriverError;
use crate::ProcessIdentity;
use crate::SpawnSpec;
use sha2::Digest;
use sha2::Sha256;
use std::path::Path;

struct SpecDigest(Sha256);
impl SpecDigest {
    fn new(kind: &[u8]) -> Self {
        let mut digest = Self(Sha256::new());
        digest.bytes(b"hepta.supervisor.physical-effect.v1");
        digest.bytes(kind);
        digest
    }
    fn bytes(&mut self, value: &[u8]) {
        self.0.update((value.len() as u64).to_le_bytes());
        self.0.update(value);
    }
    fn number(&mut self, value: u64) {
        self.0.update(value.to_le_bytes());
    }
    fn path(&mut self, value: &Path) -> Result<(), ProcessDriverError> {
        if !value.is_absolute() {
            return Err(ProcessDriverError::new(
                "fleet physical-effect paths must be absolute",
            ));
        }
        // Preserve exact OS path/argument bytes. Lossy UTF-8 and lexical
        // normalization must not merge two distinct actual process specs.
        self.bytes(value.as_os_str().as_encoded_bytes());
        Ok(())
    }
    fn command(&mut self, command: &AgentCommand) -> Result<(), ProcessDriverError> {
        self.path(&command.program)?;
        self.number(command.args.len() as u64);
        for argument in &command.args {
            self.bytes(argument.as_encoded_bytes());
        }
        Ok(())
    }
    fn identity(&mut self, identity: &ProcessIdentity) {
        self.number(identity.system_id());
        self.bytes(identity.incarnation().as_bytes());
    }
    fn finish(self) -> [u8; 32] {
        self.0.finalize().into()
    }
}

pub fn fleet_spawn_spec_sha256(spec: &SpawnSpec) -> Result<[u8; 32], ProcessDriverError> {
    let mut digest = SpecDigest::new(b"agent-spawn");
    digest.bytes(spec.agent_id.to_string().as_bytes());
    digest.number(spec.generation);
    for path in [
        &spec.fleet_root,
        &spec.workspace,
        &spec.home_root,
        &spec.run_root,
        &spec.control_socket,
        &spec.logs_root,
    ] {
        digest.path(path)?;
    }
    digest.command(&spec.command)?;
    Ok(digest.finish())
}

pub fn fleet_adopt_spec_sha256(spec: &AdoptSpec) -> Result<[u8; 32], ProcessDriverError> {
    let mut digest = SpecDigest::new(b"agent-adopt");
    digest.bytes(spec.agent_id.to_string().as_bytes());
    digest.number(spec.registry_generation);
    digest.number(spec.spawn_generation);
    for path in [
        &spec.workspace,
        &spec.home_root,
        &spec.run_root,
        &spec.control_socket,
    ] {
        digest.path(path)?;
    }
    digest.identity(&spec.identity);
    Ok(digest.finish())
}

pub fn fleet_matrix_spawn_spec_sha256(
    spec: &MatrixSpawnSpec,
) -> Result<[u8; 32], ProcessDriverError> {
    let mut digest = SpecDigest::new(b"matrix-spawn");
    digest.bytes(spec.agent_id.to_string().as_bytes());
    digest.number(spec.agent_generation);
    digest.number(spec.binding_revision);
    digest.bytes(spec.binding_digest.as_str().as_bytes());
    digest.bytes(spec.release_id.as_str().as_bytes());
    digest.bytes(spec.process_incarnation.as_bytes());
    digest.number(spec.plane_epoch);
    for path in [
        &spec.fleet_root,
        &spec.workspace,
        &spec.matrix_root,
        &spec.control_socket,
        &spec.agentd_control_socket,
        &spec.logs_root,
    ] {
        digest.path(path)?;
    }
    digest.command(&spec.command)?;
    Ok(digest.finish())
}

pub fn fleet_matrix_adopt_spec_sha256(
    spec: &MatrixAdoptSpec,
) -> Result<[u8; 32], ProcessDriverError> {
    let mut digest = SpecDigest::new(b"matrix-adopt");
    digest.bytes(spec.agent_id.to_string().as_bytes());
    digest.number(spec.agent_generation);
    digest.number(spec.binding_revision);
    digest.bytes(spec.binding_digest.as_str().as_bytes());
    digest.bytes(spec.release_id.as_str().as_bytes());
    digest.bytes(spec.process_incarnation.as_bytes());
    digest.number(spec.plane_epoch);
    digest.path(&spec.control_socket)?;
    digest.identity(&spec.identity);
    Ok(digest.finish())
}

#[cfg(all(test, unix))]
#[path = "fleet_process_binding_tests.rs"]
mod tests;
