// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Pure metadata controls: no owner thread, child process, SSH or filesystem.
use super::*;
use super::super::{Core, JoinReceipt, JoinState};
use std::collections::BTreeMap;
use std::sync::atomic::AtomicU64;
use std::sync::OnceLock;
use tokio::sync::{mpsc, Notify};
use tokio_util::sync::CancellationToken;

fn inert_proxy() -> Arc<Proxy> {
	let (sender, receiver) = mpsc::unbounded_channel();
	drop(receiver);
	Arc::new(Proxy {
		sender,
		core: Arc::new(Core {
			stop: CancellationToken::new(),
			first_stop_cause: OnceLock::new(),
			accepting: Mutex::new(true),
			children: Mutex::new(BTreeMap::new()),
			sequence: AtomicU64::new(1),
			hooks: super::super::tests::Hooks::default(),
		}),
		join: Arc::new(JoinReceipt {
			state: Mutex::new(JoinState {
				thread: None,
				started: false,
				finished: None,
			}),
			done: Notify::new(),
		}),
	})
}

#[test]
fn unpublished_and_frozen_metadata_never_initialize_a_registry() {
	let registry: OnceLock<std::result::Result<Arc<Proxy>, String>> = OnceLock::new();
	for frozen in [false, true] {
		let value = snapshot(registry.get(), frozen, None);
		assert_eq!(value["owner"]["initialization"], "not_published");
		assert_eq!(value["process_admission_frozen"], frozen);
		assert!(registry.get().is_none());
		assert_eq!(value["owner_initialization_or_replacement_performed"], false);
	}
}

#[test]
fn failed_startup_is_redacted_without_reinitialization() {
	let original: std::result::Result<Arc<Proxy>, String> =
		Err("private-host private-key /secret/startup".into());
	let value = snapshot(Some(&original), false, None);
	assert_eq!(value["owner"]["initialization"], "failed");
	assert_eq!(value["owner"]["startup_error_redacted"], true);
	assert!(!value.to_string().contains("private"));
	assert!(!value.to_string().contains("/secret"));
	assert!(original.is_err());
}

#[test]
fn first_stop_path_survives_later_shutdown_observation() {
	let proxy = inert_proxy();
	proxy.core.stop_with_cause("original_cleanup_failed");
	proxy.core.stop_with_cause("shutdown_requested");
	let original = Ok(proxy.clone());
	let value = snapshot(Some(&original), false, None);
	assert_eq!(value["owner"]["stop_requested"], true);
	assert_eq!(value["owner"]["first_recorded_stop_cause"], "original_cleanup_failed");
	assert_eq!(value["owner"]["retained_child_registry"]["value"], 0);
	assert!(proxy.core.stop.is_cancelled());
	assert!(proxy.join.state.lock().unwrap().thread.is_none());
}

#[test]
fn busy_locks_are_unknown_and_never_waited_on_or_repaired() {
	let proxy = inert_proxy();
	let original = Ok(proxy.clone());
	let gate = proxy.core.accepting.lock().unwrap();
	let children = proxy.core.children.lock().unwrap();
	let join = proxy.join.state.lock().unwrap();
	let value = snapshot(Some(&original), false, None);
	for field in ["submission_gate", "retained_child_registry", "original_join"] {
		assert_eq!(value["owner"][field]["state"], "busy");
		assert!(value["owner"][field]["value"].is_null());
	}
	assert!(*gate);
	assert!(children.is_empty());
	assert!(!join.started);
	assert!(!proxy.core.stop.is_cancelled());
}

#[test]
fn poisoned_lock_is_reported_without_clearing_or_stopping_owner() {
	let proxy = inert_proxy();
	let copied = proxy.clone();
	let panic = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
		let _held = copied.core.children.lock().unwrap();
		panic!("metadata fixture poison");
	}));
	assert!(panic.is_err());
	let original = Ok(proxy.clone());
	let value = snapshot(Some(&original), false, None);
	assert_eq!(value["owner"]["retained_child_registry"]["state"], "poisoned");
	assert!(value["owner"]["retained_child_registry"]["value"].is_null());
	assert!(proxy.core.children.is_poisoned());
	assert!(!proxy.core.stop.is_cancelled());
}

#[test]
fn completed_failed_join_is_retained_and_redacted_without_rejoin() {
	let proxy = inert_proxy();
	{
		let mut state = proxy.join.state.lock().unwrap();
		state.started = true;
		state.finished = Some(Err("private-host /secret/child".into()));
	}
	let original = Ok(proxy.clone());
	let value = snapshot(Some(&original), true, Some("transport_guard_shutdown"));
	assert_eq!(value["owner"]["original_join"]["value"]["finished"], true);
	assert_eq!(value["owner"]["original_join"]["value"]["outcome"], "error_redacted");
	assert_eq!(value["original_owner_join_or_signal_performed"], false);
	assert!(!value.to_string().contains("private-host"));
	assert!(!value.to_string().contains("/secret"));
	assert!(proxy.join.state.lock().unwrap().finished.as_ref().unwrap().is_err());
	assert!(serde_json::to_string_pretty(&value).unwrap().len() <= MAX_STATUS_BYTES);
}

#[test]
fn request_schema_rejects_host_target_and_recovery_parameters() {
	use super::super::super::DirectTransportStatusParams;
	assert!(serde_json::from_value::<DirectTransportStatusParams>(json!({})).is_ok());
	for field in ["host", "target", "pid", "restart", "replace", "reset", "job_id"] {
		let mut supplied = json!({});
		supplied[field] = json!("caller-controlled");
		assert!(serde_json::from_value::<DirectTransportStatusParams>(supplied).is_err());
	}
}
