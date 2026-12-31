// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Exact selected-record safety and redaction over owned temporary fixtures.
use super::*;
use serde_json::{json, Value};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{symlink, PermissionsExt};
use std::path::PathBuf;

fn fixture() -> (
	tempfile::TempDir,
	PathBuf,
	PathBuf,
	HostConfig,
	ProcessRefParams,
) {
	let owner = tempfile::tempdir().unwrap();
	let root = owner.path().canonicalize().unwrap().join("state");
	std::fs::create_dir(&root).unwrap();
	std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700)).unwrap();
	std::fs::create_dir(root.join("jobs")).unwrap();
	std::fs::set_permissions(root.join("jobs"), std::fs::Permissions::from_mode(0o700)).unwrap();
	let path = root.join("jobs/original.json");
	let host: HostConfig = serde_json::from_value(json!({
		"ssh_target":"never-connect.invalid", "remote_state_dir":"/PRIVATE_ROOT",
		"execution_mode":"operator", "allow_execute":false, "allow_write":false
	}))
	.unwrap();
	let record = json!({"id":"original", "host":"fixture", "created_unix_ms":1,
		"execution_mode":"operator", "ssh_target":"never-connect.invalid", "unit":"PRIVATE_UNIT",
		"remote_job_dir":"/PRIVATE_ROOT/jobs/original", "executable":"/PRIVATE_COMMAND",
		"args":["PRIVATE_ARG"], "cwd":"/PRIVATE_CWD", "env_keys":["PRIVATE_ENV"],
		"idempotency_key":"PRIVATE_KEY", "request_fingerprint":0, "request_digest":"a".repeat(64),
		"launch_state":"launch_unknown", "launch_error":"PRIVATE_ERROR /PRIVATE_PATH"});
	write(&path, &record);
	let params = ProcessRefParams {
		host: "fixture".into(),
		job_id: "original".into(),
	};
	(owner, root, path, host, params)
}

fn write(path: &Path, record: &Value) {
	std::fs::write(path, serde_json::to_vec(record).unwrap()).unwrap();
	std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600)).unwrap();
}

fn value(path: &Path) -> Value {
	serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap()
}

#[test]
fn exact_original_digest_and_bytes_are_read_without_secret_projection() {
	let (_owner, root, path, host, params) = fixture();
	let raw = std::fs::read(&path).unwrap();
	let observed = snapshot_in(&root, &host, &params, projection).unwrap();
	let output = serde_json::to_string(&observed).unwrap();
	assert!(!output.contains("PRIVATE_"));
	assert!(!output.contains("never-connect.invalid"));
	assert!(output.len() <= MAX_RESPONSE_BYTES);
	assert_eq!(observed.record.request_digest, Some("a".repeat(64)));
	assert_eq!(
		observed.record.record_sha256,
		Sha256::digest(&raw)
			.iter()
			.map(|b| format!("{b:02x}"))
			.collect::<String>()
	);
	assert_eq!(observed.record.record_bytes, raw.len() as u64);
	assert_eq!(
		observed.record.recorded_launch_state,
		Some("launch_unknown")
	);
	assert_eq!(observed.record.launch_error_class, "redacted");
	assert!(!observed.status_authoritative);
	assert_eq!(observed.historical_execution_outcome, "unknown");
	assert!(!observed.remote_observation_performed && !observed.registry_scan_performed);
	assert_eq!(std::fs::read(&path).unwrap(), raw);
	assert_eq!(std::fs::read_dir(root.join("jobs")).unwrap().count(), 1);
}

#[test]
fn legacy_absence_does_not_invent_digest_or_launch_ack() {
	let (_owner, root, path, host, params) = fixture();
	let mut record = value(&path);
	record.as_object_mut().unwrap().remove("request_digest");
	record.as_object_mut().unwrap().remove("launch_state");
	write(&path, &record);
	let observed = snapshot_in(&root, &host, &params, projection).unwrap();
	assert_eq!(observed.record.request_digest, None);
	assert_eq!(observed.record.request_digest_state, "legacy_absent");
	assert_eq!(observed.record.recorded_launch_state, None);
	assert!(!observed.record.launch_state_field_present);
	assert!(!observed.record.launch_state_recognized);
}

#[test]
fn invalid_id_and_host_are_rejected_before_directory_open() {
	let owner = tempfile::tempdir().unwrap();
	let missing = owner.path().join("absent");
	let host: HostConfig =
		serde_json::from_value(json!({"ssh_target":"unused", "remote_state_dir":"/unused"}))
			.unwrap();
	for (name, id) in [
		("", "original"),
		("fixture/other", "original"),
		("fixture", "../original"),
		("fixture", ""),
	] {
		let params = ProcessRefParams {
			host: name.into(),
			job_id: id.into(),
		};
		assert!(matches!(
			snapshot_in(&missing, &host, &params, projection),
			Err(Fault::Identity)
		));
	}
	assert!(!missing.exists());
}

#[test]
fn original_host_id_target_directory_and_mode_bindings_are_preserved() {
	for field in [
		"host",
		"id",
		"ssh_target",
		"remote_job_dir",
		"execution_mode",
	] {
		let (_owner, root, path, host, params) = fixture();
		let mut record = value(&path);
		record[field] = if field == "execution_mode" {
			json!("isolated")
		} else {
			json!("other")
		};
		write(&path, &record);
		assert!(
			matches!(
				snapshot_in(&root, &host, &params, projection),
				Err(Fault::Binding)
			),
			"{field}"
		);
	}
}

#[test]
fn complete_private_schema_and_digest_format_are_validated() {
	for (field, replacement) in [
		("args", json!([false])),
		("cwd", json!(17)),
		("env_keys", Value::Null),
		("request_digest", json!("PRIVATE_NOT_A_DIGEST")),
		("launch_error", json!([])),
	] {
		let (_owner, root, path, host, params) = fixture();
		let mut record = value(&path);
		record[field] = replacement;
		write(&path, &record);
		let error = snapshot_in(&root, &host, &params, projection)
			.err()
			.unwrap();
		assert_eq!(error, Fault::Corrupt, "{field}");
		assert!(!error.to_string().contains("PRIVATE"));
	}
}

#[test]
fn absent_root_jobs_or_record_never_creates_a_path() {
	for missing in ["root", "jobs", "record"] {
		let (_owner, root, path, host, params) = fixture();
		std::fs::remove_file(&path).unwrap();
		if missing != "record" {
			std::fs::remove_dir(root.join("jobs")).unwrap();
		}
		if missing == "root" {
			std::fs::remove_dir(&root).unwrap();
		}
		assert!(snapshot_in(&root, &host, &params, projection).is_err());
		assert!(!path.exists());
		assert_eq!(root.exists(), missing != "root");
		assert_eq!(root.join("jobs").exists(), missing == "record");
	}
}

#[test]
fn symlink_and_hardlink_receipts_are_refused() {
	for linked in ["symlink", "hardlink"] {
		let (_owner, root, path, host, params) = fixture();
		let held = root.join("held");
		if linked == "symlink" {
			std::fs::rename(&path, &held).unwrap();
			symlink(&held, &path).unwrap();
		} else {
			std::fs::hard_link(&path, &held).unwrap();
		}
		assert!(
			snapshot_in(&root, &host, &params, projection).is_err(),
			"{linked}"
		);
	}
}

#[test]
fn ownership_and_private_directory_and_file_modes_are_enforced() {
	let (_owner, root, path, host, params) = fixture();
	let info = std::fs::metadata(&path).unwrap();
	assert_eq!(
		safe_inode(&info, info.uid().wrapping_add(1)),
		Err(Fault::UnsafeRecord)
	);
	std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o640)).unwrap();
	assert!(matches!(
		snapshot_in(&root, &host, &params, projection),
		Err(Fault::UnsafeRecord)
	));
	std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600)).unwrap();
	std::fs::set_permissions(root.join("jobs"), std::fs::Permissions::from_mode(0o777)).unwrap();
	assert!(matches!(
		snapshot_in(&root, &host, &params, projection),
		Err(Fault::Root)
	));
	std::fs::set_permissions(root.join("jobs"), std::fs::Permissions::from_mode(0o700)).unwrap();
	std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o755)).unwrap();
	assert!(matches!(
		snapshot_in(&root, &host, &params, projection),
		Err(Fault::Root)
	));
}

#[test]
fn empty_oversized_directory_and_fifo_records_refuse_before_data_read() {
	for shape in ["empty", "oversized", "directory", "fifo"] {
		let (_owner, root, path, host, params) = fixture();
		if shape == "empty" || shape == "oversized" {
			std::fs::OpenOptions::new()
				.write(true)
				.open(&path)
				.unwrap()
				.set_len(if shape == "empty" {
					0
				} else {
					MAX_JOB_RECORD_BYTES + 1
				})
				.unwrap();
		} else {
			std::fs::remove_file(&path).unwrap();
			if shape == "directory" {
				std::fs::create_dir(&path).unwrap();
			} else {
				let name = std::ffi::CString::new(path.as_os_str().as_bytes()).unwrap();
				assert_eq!(unsafe { libc::mkfifo(name.as_ptr(), 0o600) }, 0);
			}
		}
		assert!(
			matches!(
				snapshot_in(&root, &host, &params, projection),
				Err(Fault::UnsafeRecord)
			),
			"{shape}"
		);
	}
}

#[test]
fn mutation_after_projection_never_returns_prepared_public_fields() {
	for changed in ["content", "mode"] {
		let (_owner, root, path, host, params) = fixture();
		let result = snapshot_in(&root, &host, &params, |record, raw, stamp| {
			let prepared = projection(record, raw, stamp)?;
			if changed == "content" {
				use std::io::Write;
				std::fs::OpenOptions::new()
					.append(true)
					.open(&path)
					.unwrap()
					.write_all(b" ")
					.unwrap();
			} else {
				std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o640)).unwrap();
			}
			Ok(prepared)
		});
		assert!(matches!(result, Err(Fault::Changed)), "{changed}");
	}
}

#[test]
fn named_record_replacement_after_read_is_refused() {
	for replacement in ["symlink", "hardlink", "directory", "fifo"] {
		let (_owner, root, path, host, params) = fixture();
		let result = snapshot_in(&root, &host, &params, |record, raw, stamp| {
			let prepared = projection(record, raw, stamp)?;
			let held = root.join("held");
			std::fs::rename(&path, &held).unwrap();
			match replacement {
				"symlink" => symlink(&held, &path).unwrap(),
				"hardlink" => std::fs::hard_link(&held, &path).unwrap(),
				"directory" => std::fs::create_dir(&path).unwrap(),
				"fifo" => {
					let name = std::ffi::CString::new(path.as_os_str().as_bytes()).unwrap();
					assert_eq!(unsafe { libc::mkfifo(name.as_ptr(), 0o600) }, 0);
				}
				_ => unreachable!(),
			}
			Ok(prepared)
		});
		assert!(matches!(result, Err(Fault::Changed)), "{replacement}");
	}
}

#[test]
fn root_and_jobs_directory_replacement_are_refused() {
	for replace_root in [false, true] {
		let (_owner, root, _path, host, params) = fixture();
		let result = snapshot_in(&root, &host, &params, |record, raw, stamp| {
			let prepared = projection(record, raw, stamp)?;
			let replaced = if replace_root {
				root.clone()
			} else {
				root.join("jobs")
			};
			std::fs::rename(&replaced, replaced.with_extension("held")).unwrap();
			std::fs::create_dir(&replaced).unwrap();
			std::fs::set_permissions(&replaced, std::fs::Permissions::from_mode(0o700)).unwrap();
			Ok(prepared)
		});
		assert!(matches!(result, Err(Fault::Changed)));
	}
}

#[test]
fn unrelated_oversized_and_corrupt_registry_members_are_not_scanned() {
	let (_owner, root, path, host, params) = fixture();
	for index in 0..128 {
		std::fs::write(root.join(format!("jobs/neighbor-{index}.json")), b"corrupt").unwrap();
	}
	let oversized = root.join("jobs/huge.json");
	std::fs::File::create(&oversized)
		.unwrap()
		.set_len(1_u64 << 40)
		.unwrap();
	let raw = std::fs::read(&path).unwrap();
	let observed = snapshot_in(&root, &host, &params, projection).unwrap();
	assert_eq!(observed.record.record_bytes, raw.len() as u64);
	assert_eq!(std::fs::read(&path).unwrap(), raw);
	assert!(!observed.registry_scan_performed);
}

#[test]
fn stored_launch_words_never_become_terminal_process_evidence() {
	for state in [
		"pending",
		"launched",
		"launch_failed",
		"launch_unknown",
		"cancelled",
		"succeeded PRIVATE",
	] {
		let (_owner, root, path, host, params) = fixture();
		let mut record = value(&path);
		record["launch_state"] = json!(state);
		write(&path, &record);
		let observed = snapshot_in(&root, &host, &params, projection).unwrap();
		assert_eq!(observed.historical_execution_outcome, "unknown");
		assert!(!observed.status_authoritative);
		if state == "succeeded PRIVATE" {
			assert_eq!(observed.record.recorded_launch_state, None);
		} else {
			assert_eq!(observed.record.recorded_launch_state, Some(state));
		}
		assert!(!serde_json::to_string(&observed)
			.unwrap()
			.contains("PRIVATE"));
	}
}

#[cfg(target_os = "linux")]
#[test]
fn full_second_read_refuses_a_previously_dirty_shared_mapping_change() {
	use std::os::fd::AsRawFd;
	let (_owner, root, path, host, params) = fixture();
	let raw = std::fs::read(&path).unwrap();
	let at = raw
		.windows(11)
		.position(|part| part == b"PRIVATE_ARG")
		.unwrap();
	let file = std::fs::OpenOptions::new()
		.read(true)
		.write(true)
		.open(&path)
		.unwrap();
	let mapping = unsafe {
		libc::mmap(
			std::ptr::null_mut(),
			raw.len(),
			libc::PROT_READ | libc::PROT_WRITE,
			libc::MAP_SHARED,
			file.as_raw_fd(),
			0,
		)
	};
	assert_ne!(mapping, libc::MAP_FAILED);
	unsafe { std::ptr::write_volatile(mapping.cast::<u8>().add(at), b'Q') };
	let result = snapshot_in(&root, &host, &params, |record, raw, stamp| {
		let prepared = projection(record, raw, stamp)?;
		unsafe { std::ptr::write_volatile(mapping.cast::<u8>().add(at), b'R') };
		Ok(prepared)
	});
	let changed = std::fs::read(&path).unwrap()[at] == b'R';
	let unmap = unsafe { libc::munmap(mapping, raw.len()) };
	assert_eq!(unmap, 0);
	assert!(changed);
	assert!(matches!(result, Err(Fault::Changed)));
}

#[test]
fn installed_owner_and_registry_gate_are_required_without_remote_execution() {
	let (_owner, root, path, host, params) = fixture();
	let config =
		serde_json::from_value(serde_json::json!({"state_dir":root,"hosts":{"fixture":host}}))
			.unwrap();
	crate::mcp::runtime::init_runtime(config).unwrap();
	assert!(observe(params.clone()).is_ok());
	let wrong = ProcessRefParams {
		host: "unconfigured".into(),
		job_id: params.job_id.clone(),
	};
	assert_eq!(observe(wrong), Err(Fault::HostDenied));
	let guard = REGISTRY_ACCESS.write().unwrap();
	assert_eq!(observe(params.clone()), Err(Fault::RegistryBusy));
	drop(guard);
	let lock = root.join("controller.owner.lock");
	std::fs::rename(&lock, root.join("held-owner-lock")).unwrap();
	std::fs::write(&lock, []).unwrap();
	std::fs::set_permissions(&lock, std::fs::Permissions::from_mode(0o600)).unwrap();
	assert_eq!(observe(params), Err(Fault::OwnerUnavailable));
	assert_eq!(value(&path)["launch_state"], "launch_unknown");
}
