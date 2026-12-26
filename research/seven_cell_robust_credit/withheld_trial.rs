fn bit(action: &str) -> TestResult<u8> {
    match action {
        "abstain" => Ok(0),
        "read" => Ok(1),
        _ => Err("unknown action".into()),
    }
}

fn exchange(frame: [u8; 4]) -> TestResult<u8> {
    let socket = std::env::var_os("HEPTA_TEST_DELAYED_SCORE").ok_or("label observer")?;
    let mut peer = UnixStream::connect(socket)?;
    let limit = Some(Duration::from_secs(3));
    peer.set_read_timeout(limit)?;
    peer.set_write_timeout(limit)?;
    peer.write_all(&frame)?;
    peer.shutdown(std::net::Shutdown::Write)?;
    let mut response = [0u8; 3];
    peer.read_exact(&mut response)?;
    if response[..2] != frame[..2] || response[2] > 2 {
        return Err("out-of-sequence observation".into());
    }
    Ok(response[2])
}

fn commit(index: u8, first: &str, next: Option<&str>) -> TestResult<()> {
    let other = next.map(bit).transpose()?.unwrap_or(2);
    assert_eq!(exchange([1, index, bit(first)?, other])?, 2);
    Ok(())
}

async fn trial(
    host: &mut host::DriverHost,
    control: &mut DurableInferenceControl,
    server: &wiremock::MockServer,
    name: &str,
    action: &'static str,
) -> TestResult<Capture> {
    let pos = match name {
        "capture-first" => 0,
        "a-abstain" => 1,
        "b-proposal" => 2,
        "b-parent" => 3,
        "c-next-use" => 4,
        "b2-proposal" => 5,
        "b2-parent" => 6,
        "c2-next" => 7,
        _ => return Err("unassigned outcome".into()),
    };
    let a = bit(action)?;
    let mode = observer::ObserverMode::Priced {
        expected: action,
        settle: Arc::new(move || {
            let value = exchange([2, pos, a, 2]).map_err(|e| e.to_string())?;
            match value {
                0 => Ok(FixedQ32::ZERO),
                1 => Ok(FixedQ32::ONE),
                _ => Err("unscored".into()),
            }
        }),
    };
    let capture = observed_trial(host, control, server, name, action, mode).await?;
    assert_eq!(capture.intent.outcome.unit_profile_digest,
        fixture::digest("withheld-paired-binary-v1"));
    let value = capture.intent.outcome.value.ok_or("terminal value")?;
    assert!(value == FixedQ32::ONE || value == FixedQ32::ZERO);
    assert_eq!(exchange([3, pos, a, u8::from(value == FixedQ32::ONE)])?, 2);
    Ok(capture)
}
