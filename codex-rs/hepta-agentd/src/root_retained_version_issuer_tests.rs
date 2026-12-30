//! Socket fixtures exercise wrapper admission and one-use state separately.
//! The denial fixture does not stand in for deployed Root authorization.

use super::OriginalRootRetainedVersionIssuerV1;
use super::OriginalVersionIssuerAccessV1;
use crate::final_use_issuer::AgentdFinalUseIssuerError;
use crate::final_use_issuer::AgentdFinalUseIssuerPeer;
use crate::final_use_issuer::AgentdUnixFinalUseGrantProvider;
use codex_hepta_contracts::FinalUseBinding;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::io::Read;
use std::io::Write;
use std::os::fd::FromRawFd;
use std::os::fd::OwnedFd;
use std::os::unix::net::UnixStream;
use std::thread;
use std::time::Duration;

fn peer() -> AgentdFinalUseIssuerPeer {
    AgentdFinalUseIssuerPeer {
        // SAFETY: geteuid has no arguments or memory preconditions.
        uid: unsafe { libc::geteuid() },
        pid: std::process::id(),
    }
}

fn original_pidfd() -> OwnedFd {
    // SAFETY: the live fixture PID and zero flags request a newly owned pidfd.
    let fd = unsafe { libc::syscall(libc::SYS_pidfd_open, std::process::id(), 0) };
    assert!(fd >= 0);
    // SAFETY: the successful syscall transferred sole descriptor ownership.
    unsafe { OwnedFd::from_raw_fd(fd as i32) }
}

fn pair() -> (UnixStream, UnixStream) {
    let (client, server) = UnixStream::pair().unwrap();
    server
        .set_read_timeout(Some(Duration::from_secs(2)))
        .unwrap();
    server
        .set_write_timeout(Some(Duration::from_secs(2)))
        .unwrap();
    (client, server)
}

fn unprotected() -> (AgentdUnixFinalUseGrantProvider, UnixStream) {
    let (client, server) = pair();
    (
        AgentdUnixFinalUseGrantProvider::from_stream(client, peer(), Duration::from_secs(1))
            .unwrap(),
        server,
    )
}

#[test]
fn version_issuer_conversions_require_original_root_custody() {
    for model in [false, true] {
        let (provider, mut server) = unprotected();
        let error = if model {
            provider.into_original_model_version_issuer().err()
        } else {
            provider.into_original_retained_version_issuer().err()
        };
        assert_eq!(error, Some(AgentdFinalUseIssuerError::InvalidConfiguration));
        assert_eq!(server.read(&mut [0]).unwrap(), 0);
    }
}

#[test]
fn version_issuer_conversions_check_the_observed_original_uid() {
    for model in [false, true] {
        let (client, mut server) = pair();
        let actual = peer();
        let provider = AgentdUnixFinalUseGrantProvider::protected_stream(
            client,
            actual.pid,
            original_pidfd(),
            Duration::from_secs(1),
            Duration::from_secs(3),
            actual.uid,
        )
        .unwrap();
        assert_eq!(
            provider.protected_root.as_ref().unwrap().original_uid,
            actual.uid
        );
        let error = if model {
            provider.into_original_model_version_issuer().err()
        } else {
            provider.into_original_retained_version_issuer().err()
        };
        assert_eq!(
            error,
            (actual.uid != 0).then_some(AgentdFinalUseIssuerError::PeerDenied)
        );
        assert_eq!(server.read(&mut [0]).unwrap(), 0);
    }
}

#[test]
fn retained_version_denial_consumes_one_original_request() {
    let (provider, mut server) = unprotected();
    // This module-private fixture isolates the one-use wrapper. Production
    // admission is exercised separately above using the actual peer and pidfd.
    let mut issuer = OriginalRootRetainedVersionIssuerV1 {
        provider,
        access: OriginalVersionIssuerAccessV1::Available,
    };
    let binding = FinalUseBinding {
        subject_id: "original-version-test".into(),
        destination_id: "agentd.cell-generation.next-task-same-model".into(),
        request_sha256: [1; 32],
        scope_sha256: [2; 32],
        payload_sha256: [3; 32],
    };
    let mut invalid = binding.clone();
    invalid.destination_id = "agentd.cell-generation.replace-drained".into();
    assert_eq!(
        issuer.request_for_original_retained_version(&invalid),
        Err(AgentdFinalUseIssuerError::BindingMismatch)
    );
    let mut invalid = binding.clone();
    invalid.scope_sha256 = [0; 32];
    assert_eq!(
        issuer.request_for_original_retained_version(&invalid),
        Err(AgentdFinalUseIssuerError::BindingMismatch)
    );
    let expected = binding.clone();
    let worker = thread::spawn(move || {
        let mut length = [0; 4];
        server.read_exact(&mut length).unwrap();
        let length = u32::from_be_bytes(length) as usize;
        assert!(length > 0 && length <= 16 * 1024);
        let mut frame = vec![0; length];
        server.read_exact(&mut frame).unwrap();
        assert_eq!(
            serde_json::from_slice::<serde_json::Value>(&frame).unwrap(),
            json!({
                "schema_version": 1,
                "operation": "runtime.agentd.production_operation",
                "binding": expected
            })
        );
        let response = serde_json::to_vec(&json!({
            "schema_version": 1,
            "revocations": {
                "authority_epoch": 1,
                "revision": 1,
                "revoked_grant_ids": []
            },
            "grant": null,
            "denial_reason": "explicit fixture denial"
        }))
        .unwrap();
        server
            .write_all(&(response.len() as u32).to_be_bytes())
            .unwrap();
        server.write_all(&response).unwrap();
        assert_eq!(server.read(&mut [0]).unwrap(), 0);
    });
    assert_eq!(
        issuer.request_for_original_retained_version(&binding),
        Err(AgentdFinalUseIssuerError::Denied)
    );
    assert_eq!(
        issuer.request_for_original_retained_version(&binding),
        Err(AgentdFinalUseIssuerError::ChannelClosed)
    );
    drop(issuer);
    worker.join().unwrap();
}
