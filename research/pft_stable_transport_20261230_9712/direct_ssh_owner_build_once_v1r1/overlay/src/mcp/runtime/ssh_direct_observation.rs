// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Bounded, non-initializing observations of the original direct SSH owner.
use super::{Proxy, DIRECT, FIRST_ADMISSION_FREEZE, FROZEN};
use anyhow::{bail, Result};
use serde::Serialize;
use serde_json::{json, Value};
use std::sync::atomic::Ordering;
use std::sync::{Arc, Mutex, TryLockError};

const MAX_STATUS_BYTES: usize = 4096;

fn read_lock<T, R: Serialize>(lock: &Mutex<T>, read: impl FnOnce(&T) -> R) -> Value {
	// Observation never waits behind spawn/cleanup and never repairs poison.
	let (state, value) = match lock.try_lock() {
		Ok(guard) => ("observed", Some(read(&guard))),
		Err(TryLockError::WouldBlock) => ("busy", None),
		Err(TryLockError::Poisoned(_)) => ("poisoned", None),
	};
	json!({"state": state, "value": value})
}

fn snapshot(
	direct: Option<&std::result::Result<Arc<Proxy>, String>>,
	admission_frozen: bool,
	first_admission_freeze: Option<&'static str>,
) -> Value {
	let owner = match direct {
		None => json!({"initialization": "not_published"}),
		Some(Err(_)) => {
			// The original startup error may contain local paths or destinations.
			json!({"initialization": "failed", "startup_error_redacted": true})
		}
		Some(Ok(proxy)) => json!({
			"initialization": "registered",
			"stop_requested": proxy.core.stop.is_cancelled(),
			"first_recorded_stop_cause": proxy.core.first_stop_cause.get().copied(),
			"request_queue_closed": proxy.sender.is_closed(),
			"submission_gate": read_lock(&proxy.core.accepting, |value| *value),
			"retained_child_registry": read_lock(&proxy.core.children, |value| value.len()),
			"original_join": read_lock(&proxy.join.state, |state| json!({
				"requested": state.started,
				"finished": state.finished.is_some(),
				"outcome": state.finished.as_ref().map(|result| {
					if result.is_ok() { "success" } else { "error_redacted" }
				}),
				"thread_handle_present": state.thread.is_some(),
				"thread_finished_observed": state.thread.as_ref().map(|thread| thread.is_finished()),
			})),
		}),
	};
	json!({
		"schema": "hepta-direct-ssh-owner-status-v1",
		"scope": "current_controller_process",
		"process_admission_frozen": admission_frozen,
		"first_recorded_admission_freeze": first_admission_freeze,
		"owner": owner,
		"non_atomic_observation": true,
		"unpublished_may_include_initialization_in_progress": true,
		"zero_effect_flags_scope": "this_status_observation_only",
		"unavailable_lock_values_are_unknown": true,
		"first_cause_is_recorded_path_not_proven_root_cause": true,
		"retained_child_count_is_not_unreaped_or_remote_job_count": true,
		"process_volatile_no_retrospective_history": true,
		"remote_job_state": "not_observed",
		"automatic_retry": false,
		"owner_initialization_or_replacement_performed": false,
		"network_or_child_process_started": false,
		"original_owner_join_or_signal_performed": false,
	})
}

pub(super) fn status() -> Result<String> {
	// get(), never get_or_init()/shared(): a status read cannot start transport.
	let value = snapshot(
		DIRECT.get(),
		FROZEN.load(Ordering::Acquire),
		FIRST_ADMISSION_FREEZE.get().copied(),
	);
	let encoded = serde_json::to_string_pretty(&value)?;
	if encoded.len() > MAX_STATUS_BYTES {
		bail!("direct SSH owner metadata exceeds its fixed response budget");
	}
	Ok(encoded)
}

#[cfg(all(test, unix))]
#[path = "ssh_direct_observation_tests.rs"]
mod tests;
