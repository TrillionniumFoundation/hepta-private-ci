//! Real root-signed distribution windows and wall-clock acceptance boundaries.
//! Synthetic keys do not establish independent production key custody.

use super::*;
use pretty_assertions::assert_eq;
use std::io::Read;

fn require_live_raw_signature(fixture: &Fixture) -> anyhow::Result<()> {
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    fixture.verifier.verify(
        LearningEvidenceRoleV1::Observer,
        &fixture.signature,
        &learning_iteration_receipt_signing_bytes_v1(&fixture.receipt)?,
        now,
    )?;
    Ok(())
}

#[tokio::test]
async fn public_constructor_requires_current_root_signed_distribution() -> anyhow::Result<()> {
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    for (activated_at, expires_at) in [(now - 120, now - 60), (now + 60, now + 120)] {
        let fixture = Fixture::with_distribution_window(activated_at, expires_at)?;
        require_live_raw_signature(&fixture)?;
        let (stream, mut server) = UnixStream::pair()?;
        let original = identity(std::process::id())?;
        let peer = LearningIterationEvidencePeerV1 {
            pid: original.pid,
            // SAFETY: read the fixture's existing UID without changing custody.
            uid: unsafe { libc::geteuid() },
            boot_id: original.boot_id,
            process_start_ticks: original.process_start_ticks,
            actor_id: fixture.receipt.actor_id,
        };
        assert!(matches!(
            LearningIterationEvidenceClientV1::from_owner_stream(
                stream,
                peer,
                pidfd(std::process::id())?,
                fixture.initial,
                fixture.trust,
                Duration::from_millis(/*millis*/ 500),
                Duration::from_secs(/*secs*/ 5),
            ),
            Err(Error::Evidence(SignedEvidenceError::InvalidTrust))
        ));
        assert_eq!(server.read(&mut [0])?, 0);
    }
    Ok(())
}

#[tokio::test]
async fn stale_distribution_consumes_lane_before_request_even_with_live_signature()
-> anyhow::Result<()> {
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    for (activated_at, expires_at) in [(now - 120, now - 60), (now + 60, now + 120)] {
        let fixture = Fixture::with_distribution_window(activated_at, expires_at)?;
        require_live_raw_signature(&fixture)?;
        // The private transport fixture retains a genuinely activated trust
        // object at a later/earlier wall clock, without bypassing readback.
        let (client, mut server) = fixture.client()?;
        assert!(matches!(
            client.readback(&fixture.initial, &fixture.receipt).await,
            Err(Error::Evidence(SignedEvidenceError::InvalidTrust))
        ));
        assert_eq!(server.read(&mut [0])?, 0);
        assert!(matches!(
            client.readback(&fixture.initial, &fixture.receipt).await,
            Err(Error::OwnerUnavailable(_))
        ));
    }
    Ok(())
}

#[tokio::test]
async fn distribution_expiring_during_reply_rejects_live_signature_and_consumes_lane()
-> anyhow::Result<()> {
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    let expires_at = now + 2;
    let fixture = Fixture::with_distribution_window(now - 60, expires_at)?;
    let (client, mut server) = fixture.client()?;
    let deadline = UNIX_EPOCH + Duration::from_secs(expires_at);
    // Cross the real wall-clock boundary inside the unchanged 500 ms frame
    // budget. No injected clock or substitute trust object is used by readback.
    let start = deadline - Duration::from_millis(/*millis*/ 250);
    if let Ok(wait) = start.duration_since(SystemTime::now()) {
        tokio::time::sleep(wait).await;
    }
    anyhow::ensure!(SystemTime::now() < deadline, "missed live request boundary");
    let evidence = fixture.evidence();
    let signature = fixture.signature.clone();
    let verifier = fixture.verifier.clone();
    let trust = fixture.trust.clone();
    let payload = learning_iteration_receipt_signing_bytes_v1(&fixture.receipt)?;
    let peer = std::thread::spawn(move || -> anyhow::Result<()> {
        let request = read_request(&mut server)?;
        anyhow::ensure!(SystemTime::now() < deadline, "request must precede expiry");
        if let Ok(wait) = deadline.duration_since(SystemTime::now()) {
            std::thread::sleep(wait + Duration::from_millis(/*millis*/ 1));
        }
        let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
        assert!(!trust.is_current_at(now));
        verifier.verify(LearningEvidenceRoleV1::Observer, &signature, &payload, now)?;
        reply(&mut server, &response(request, evidence))?;
        assert_eq!(server.read(&mut [0])?, 0);
        Ok(())
    });
    let result = client.readback(&fixture.initial, &fixture.receipt).await;
    peer.join().expect("current trust evidence peer")?;
    assert!(matches!(
        result,
        Err(Error::Evidence(SignedEvidenceError::InvalidTrust))
    ));
    assert!(matches!(
        client.readback(&fixture.initial, &fixture.receipt).await,
        Err(Error::OwnerUnavailable(_))
    ));
    Ok(())
}

#[tokio::test]
async fn failed_current_trust_consumes_idle_lane_and_cannot_be_reactivated_by_an_earlier_time()
-> anyhow::Result<()> {
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    let activated_at = now - 120;
    let fixture = Fixture::with_distribution_window(activated_at, now - 60)?;
    require_live_raw_signature(&fixture)?;
    assert!(fixture.trust.is_current_at(activated_at));
    let (client, mut server) = fixture.client()?;
    assert!(matches!(
        client.require_current_trust_at(now),
        Err(Error::Evidence(SignedEvidenceError::InvalidTrust))
    ));
    assert_eq!(server.read(&mut [0])?, 0);
    assert!(matches!(
        client.require_current_trust_at(activated_at),
        Err(Error::Evidence(SignedEvidenceError::InvalidTrust))
    ));
    assert!(client.channel.lock().expect("evidence lane").is_none());
    Ok(())
}
