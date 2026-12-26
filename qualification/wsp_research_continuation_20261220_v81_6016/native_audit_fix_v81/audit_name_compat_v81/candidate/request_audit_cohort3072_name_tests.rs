// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Six-case qualification is limited to metadata admission, never weight dispatch.
use super::*;
use std::os::unix::fs::PermissionsExt;

const REGISTERED: [&str; 3] = [
	"weight_cohort3072_patch_v1",
	"weight_cohort3072_restore_v1",
	"weight_cohort3072_status_v1",
];

fn root() -> tempfile::TempDir {
	tempfile::Builder::new()
		.permissions(std::fs::Permissions::from_mode(0o700))
		.tempdir_in(std::env::temp_dir().canonicalize().unwrap())
		.unwrap()
}

#[test]
fn three_registered_tools_round_trip_serial_audit() {
	let temporary = root();
	let owner = "a".repeat(64);
	for tool in REGISTERED {
		let ticket = begin_with_read_at(temporary.path(), &owner, tool, None).unwrap();
		let id = ticket.request_id().to_owned();
		let before = observation_at(temporary.path(), &owner, &id).unwrap();
		assert_eq!(before.identity.tool_name, tool);
		assert_eq!(before.state, "accepted");
		let filename = format!("{id}.json");
		{
			let archive = open_archive(temporary.path()).unwrap();
			let directory = archive.directory_for_existing(&filename).unwrap();
			let record = read_record(directory, &filename).unwrap();
			assert_eq!(record.tool_name, tool);
			assert!(record.state == DurableState::Unknown);
		}
		finish_sync(ticket, AuditCompletion::Completed).unwrap();
		let after = observation_at(temporary.path(), &owner, &id).unwrap();
		assert_eq!(after.identity.tool_name, tool);
		assert_eq!(after.state, "completed");
		assert!(after.elapsed_ms.is_some());
		let archive = open_archive(temporary.path()).unwrap();
		let directory = archive.directory_for_existing(&filename).unwrap();
		let record = read_record(directory, &filename).unwrap();
		assert_eq!(record.tool_name, tool);
		assert!(record.state == DurableState::Completed);
	}
}

#[test]
fn unknown_digit_names_and_legacy_bounds_remain_rejected() {
	let temporary = root();
	let owner = "b".repeat(64);
	for legacy in ["host_list", "rea_inspect_model", "_unknown_tool", "_"] {
		assert!(valid_tool(legacy));
	}
	assert!(valid_tool(&"a".repeat(64)));
	for invalid in [
		"", "host_list1", "weight_cohort3072_patch_v2",
		"weight_cohort3072_patch_v1_extra", "weight_cohort3073_patch_v1",
		"weight_cohort3072_patch_v01", "WEIGHT_COHORT3072_PATCH_V1",
		"weight-cohort3072-patch-v1", "非原生工具",
	] {
		assert!(!valid_tool(invalid));
		assert!(begin_with_read_at(temporary.path(), &owner, invalid, None).is_err());
	}
	assert!(!valid_tool(&"a".repeat(65)));
	assert!(begin_with_read_at(temporary.path(), &owner, &"a".repeat(65), None).is_err());
	assert_eq!(std::fs::read_dir(temporary.path()).unwrap().count(), 0);
}

#[test]
fn registered_tool_does_not_bypass_unwritable_audit() {
	// Ordinary disposable directory permissions, no injected I/O/crash failure.
	// The approved build runs as the existing non-root operator.
	assert_ne!(unsafe { libc::geteuid() }, 0);
	for tool in REGISTERED {
		let temporary = root();
		std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o500)).unwrap();
		let refused = begin_with_read_at(temporary.path(), &"c".repeat(64), tool, None);
		std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
		assert!(refused.is_err());
		assert_eq!(std::fs::read_dir(temporary.path()).unwrap().count(), 0);
	}
}
