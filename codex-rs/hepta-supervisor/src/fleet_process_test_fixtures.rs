use crate::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::ReleaseId;
use std::path::PathBuf;

pub(crate) fn spawn() -> SpawnSpec {
    SpawnSpec {
        agent_id: AgentId::parse("00000000-0000-7000-8000-000000000001").expect("agent"),
        generation: 2,
        fleet_root: PathBuf::from("/fleet"),
        workspace: PathBuf::from("/workspace"),
        home_root: PathBuf::from("/home/agent"),
        run_root: PathBuf::from("/run/agent"),
        control_socket: PathBuf::from("/run/agent/control.sock"),
        logs_root: PathBuf::from("/logs/agent"),
        command: AgentCommand {
            program: PathBuf::from("/bin/agent"),
            args: vec!["--fixture".into()],
        },
    }
}
pub(crate) fn adopt() -> AdoptSpec {
    let spawn = spawn();
    AdoptSpec {
        agent_id: spawn.agent_id,
        registry_generation: 3,
        spawn_generation: spawn.generation,
        workspace: spawn.workspace,
        home_root: spawn.home_root,
        run_root: spawn.run_root,
        control_socket: spawn.control_socket,
        identity: ProcessIdentity::new(123, "actual-process-incarnation").expect("identity"),
    }
}
pub(crate) fn matrix_spawn() -> MatrixSpawnSpec {
    let spawn = spawn();
    MatrixSpawnSpec {
        agent_id: spawn.agent_id,
        agent_generation: spawn.generation,
        binding_revision: 4,
        binding_digest: Sha256Digest::for_bytes(b"binding"),
        release_id: ReleaseId::parse("release-one").expect("release"),
        process_incarnation: "matrix-incarnation".into(),
        plane_epoch: 5,
        fleet_root: spawn.fleet_root,
        workspace: spawn.workspace,
        matrix_root: PathBuf::from("/run/matrix"),
        control_socket: PathBuf::from("/run/matrix/control.sock"),
        agentd_control_socket: spawn.control_socket,
        logs_root: PathBuf::from("/logs/matrix"),
        command: AgentCommand {
            program: PathBuf::from("/bin/matrix"),
            args: vec!["--fixture".into()],
        },
    }
}
pub(crate) fn matrix_adopt() -> MatrixAdoptSpec {
    let spawn = matrix_spawn();
    MatrixAdoptSpec {
        agent_id: spawn.agent_id,
        agent_generation: spawn.agent_generation,
        binding_revision: spawn.binding_revision,
        binding_digest: spawn.binding_digest,
        release_id: spawn.release_id,
        process_incarnation: spawn.process_incarnation,
        plane_epoch: spawn.plane_epoch,
        control_socket: spawn.control_socket,
        identity: ProcessIdentity::new(456, "actual-matrix-process").expect("identity"),
    }
}
