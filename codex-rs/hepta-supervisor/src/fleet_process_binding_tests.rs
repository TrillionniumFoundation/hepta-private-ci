use super::*;
use crate::fleet_process_test_fixtures as fixtures;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::ReleaseId;
use std::path::PathBuf;

#[test]
fn spawn_binding_covers_every_actual_path_command_and_generation() {
    let original = fixtures::spawn();
    let baseline = fleet_spawn_spec_sha256(&original).expect("baseline");
    for field in 0..11 {
        let mut spec = original.clone();
        match field {
            0 => {
                spec.agent_id =
                    AgentId::parse("00000000-0000-7000-8000-000000000002").expect("other agent")
            }
            1 => spec.generation += 1,
            2 => spec.fleet_root = PathBuf::from("/other/fleet"),
            3 => spec.workspace = PathBuf::from("/other/workspace"),
            4 => spec.home_root = PathBuf::from("/other/home"),
            5 => spec.run_root = PathBuf::from("/other/run"),
            6 => spec.control_socket = PathBuf::from("/other/control.sock"),
            7 => spec.logs_root = PathBuf::from("/other/logs"),
            8 => spec.command.program = PathBuf::from("/other/program"),
            9 => spec.command.args.push("other".into()),
            10 => spec.command.args = vec!["--fix".into(), "ture".into()],
            _ => unreachable!(),
        }
        assert_ne!(
            fleet_spawn_spec_sha256(&spec).expect("changed spec"),
            baseline,
            "field {field}"
        );
    }
    let mut relative = original;
    relative.command.program = PathBuf::from("relative-program");
    assert!(fleet_spawn_spec_sha256(&relative).is_err());
}

#[test]
fn adoption_binds_both_generations_and_the_exact_observed_process() {
    let original = fixtures::adopt();
    let baseline = fleet_adopt_spec_sha256(&original).expect("baseline");
    for field in 0..9 {
        let mut spec = original.clone();
        match field {
            0 => {
                spec.agent_id =
                    AgentId::parse("00000000-0000-7000-8000-000000000002").expect("agent")
            }
            1 => spec.registry_generation += 1,
            2 => spec.spawn_generation += 1,
            3 => spec.workspace = PathBuf::from("/other/workspace"),
            4 => spec.home_root = PathBuf::from("/other/home"),
            5 => spec.run_root = PathBuf::from("/other/run"),
            6 => spec.control_socket = PathBuf::from("/other/control.sock"),
            7 => {
                spec.identity =
                    ProcessIdentity::new(124, original.identity.incarnation()).expect("other PID")
            }
            8 => {
                spec.identity =
                    ProcessIdentity::new(123, "different-incarnation").expect("other incarnation")
            }
            _ => unreachable!(),
        }
        assert_ne!(
            fleet_adopt_spec_sha256(&spec).expect("changed spec"),
            baseline,
            "field {field}"
        );
    }
}

#[test]
fn matrix_effects_have_distinct_domains_and_bind_the_companion_plane() {
    let spawn = fixtures::matrix_spawn();
    let baseline = fleet_matrix_spawn_spec_sha256(&spawn).expect("baseline");
    for field in 0..15 {
        let mut spec = spawn.clone();
        match field {
            0 => {
                spec.agent_id =
                    AgentId::parse("00000000-0000-7000-8000-000000000002").expect("agent")
            }
            1 => spec.agent_generation += 1,
            2 => spec.binding_revision += 1,
            3 => spec.binding_digest = Sha256Digest::for_bytes(b"other binding"),
            4 => spec.release_id = ReleaseId::parse("other-release").expect("release"),
            5 => spec.process_incarnation.push_str("-other"),
            6 => spec.plane_epoch += 1,
            7 => spec.fleet_root = PathBuf::from("/other/fleet"),
            8 => spec.workspace = PathBuf::from("/other/workspace"),
            9 => spec.matrix_root = PathBuf::from("/other/matrix"),
            10 => spec.control_socket = PathBuf::from("/other/control.sock"),
            11 => spec.agentd_control_socket = PathBuf::from("/other/agent-control.sock"),
            12 => spec.logs_root = PathBuf::from("/other/logs"),
            13 => spec.command.program = PathBuf::from("/other/program"),
            14 => spec.command.args.push("other".into()),
            _ => unreachable!(),
        }
        assert_ne!(
            fleet_matrix_spawn_spec_sha256(&spec).expect("changed spec"),
            baseline,
            "field {field}"
        );
    }
    assert_ne!(
        baseline,
        fleet_spawn_spec_sha256(&fixtures::spawn()).expect("agent domain")
    );
    let adopt = fixtures::matrix_adopt();
    let adoption = fleet_matrix_adopt_spec_sha256(&adopt).expect("adoption");
    assert_ne!(baseline, adoption);
    for field in 0..10 {
        let mut changed = adopt.clone();
        match field {
            0 => {
                changed.agent_id =
                    AgentId::parse("00000000-0000-7000-8000-000000000002").expect("agent")
            }
            1 => changed.agent_generation += 1,
            2 => changed.binding_revision += 1,
            3 => changed.binding_digest = Sha256Digest::for_bytes(b"other binding"),
            4 => changed.release_id = ReleaseId::parse("other-release").expect("release"),
            5 => changed.process_incarnation.push_str("-other"),
            6 => changed.plane_epoch += 1,
            7 => changed.control_socket = PathBuf::from("/other/control.sock"),
            8 => {
                changed.identity = ProcessIdentity::new(457, "actual-matrix-process")
                    .expect("different actual PID")
            }
            9 => {
                changed.identity = ProcessIdentity::new(456, "different-incarnation")
                    .expect("different incarnation")
            }
            _ => unreachable!(),
        }
        assert_ne!(
            adoption,
            fleet_matrix_adopt_spec_sha256(&changed).expect("changed adoption"),
            "adoption field {field}"
        );
    }
}

#[cfg(unix)]
#[test]
fn non_utf8_arguments_are_not_lossily_merged() {
    use std::os::unix::ffi::OsStringExt;
    let mut one = fixtures::spawn();
    let mut two = one.clone();
    one.command.args = vec![std::ffi::OsString::from_vec(vec![0xff])];
    two.command.args = vec![std::ffi::OsString::from_vec(vec![0xfe])];
    assert_ne!(
        fleet_spawn_spec_sha256(&one).expect("one"),
        fleet_spawn_spec_sha256(&two).expect("two")
    );
}

#[test]
fn physical_spec_encoding_matches_independent_vectors() {
    assert_eq!(
        fleet_spawn_spec_sha256(&fixtures::spawn()).expect("agent_spawn"),
        [
            0xac, 0xc6, 0x39, 0xc9, 0xac, 0x7a, 0x6b, 0x19, 0x8a, 0xcb, 0xf1, 0xb8, 0x67, 0xb6,
            0x30, 0x8b, 0x6d, 0xd7, 0xfd, 0x45, 0x15, 0x40, 0x22, 0xd6, 0x24, 0xd3, 0x31, 0x81,
            0x2e, 0xa5, 0xf4, 0xab
        ]
    );
    assert_eq!(
        fleet_adopt_spec_sha256(&fixtures::adopt()).expect("agent_adopt"),
        [
            0x49, 0xf8, 0xb0, 0x47, 0x8b, 0x3c, 0x46, 0x86, 0xf5, 0x28, 0xcc, 0x34, 0x69, 0xdc,
            0xd3, 0xf4, 0x0a, 0x18, 0x1b, 0x63, 0x36, 0xf0, 0xbf, 0x96, 0xfa, 0xa8, 0x8e, 0x7e,
            0x06, 0x23, 0x2c, 0x93
        ]
    );
    assert_eq!(
        fleet_matrix_spawn_spec_sha256(&fixtures::matrix_spawn()).expect("matrix_spawn"),
        [
            0x24, 0x84, 0xce, 0x05, 0x72, 0x4d, 0xbf, 0x74, 0xc7, 0xb8, 0xf5, 0xb2, 0x4a, 0x6c,
            0x29, 0x8a, 0xeb, 0x61, 0x74, 0xc1, 0xb6, 0x51, 0x03, 0xa7, 0xe8, 0x06, 0xb2, 0x0d,
            0xe4, 0x99, 0x65, 0x58
        ]
    );
    assert_eq!(
        fleet_matrix_adopt_spec_sha256(&fixtures::matrix_adopt()).expect("matrix_adopt"),
        [
            0xb1, 0xde, 0x08, 0x9c, 0x3e, 0xd8, 0x4d, 0x14, 0xd7, 0xb2, 0x00, 0x7b, 0x5d, 0x51,
            0xd9, 0x97, 0xb5, 0xf5, 0x3f, 0xf5, 0xfd, 0xd4, 0xc9, 0x18, 0xef, 0xcd, 0x7a, 0xd4,
            0x21, 0xfc, 0x21, 0x2f
        ]
    );
}
