// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! The optional production coordinator must use the same exact-name policy.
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
fn three_registered_tools_round_trip_batch_audit() {
	let temporary = root();
	let owner = "d".repeat(64);
	// Local production coordinator; do not change the process-global option.
	let coordinator = Coordinator::new().unwrap();
	for tool in REGISTERED {
		let ticket = coordinator.begin(temporary.path().to_owned(), owner.clone(), tool.into(), None).unwrap();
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
		coordinator.finish(temporary.path().to_owned(), ticket, AuditCompletion::Completed).unwrap();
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
fn unknown_digit_names_rejected_before_batch_disk_admission() {
	let temporary = root();
	let coordinator = Coordinator::new().unwrap();
	for tool in [
		"host_list1", "weight_cohort3072_patch_v2",
		"weight_cohort3072_patch_v1_extra", "weight_cohort3073_patch_v1",
		"weight_cohort3072_patch_v01",
	] {
		assert!(coordinator.begin(temporary.path().to_owned(), "e".repeat(64), tool.into(), None).is_err());
	}
	assert_eq!(std::fs::read_dir(temporary.path()).unwrap().count(), 0);
}

#[test]
fn registered_tool_does_not_bypass_unwritable_batch_audit() {
	assert_ne!(unsafe { libc::geteuid() }, 0);
	let coordinator = Coordinator::new().unwrap();
	for tool in REGISTERED {
		let temporary = root();
		std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o500)).unwrap();
		let refused = coordinator.begin(temporary.path().to_owned(), "f".repeat(64), tool.into(), None);
		std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
		assert!(refused.is_err());
		assert_eq!(std::fs::read_dir(temporary.path()).unwrap().count(), 0);
	}
}
