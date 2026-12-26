fn bit(action: &str) -> TestResult<u8> {
    match action {
        "abstain" => Ok(0),
        "read" => Ok(1),
        _ => Err("unknown action".into()),
    }
}

fn transact(code: u8, index: u8, action: u8, detail: i64) -> TestResult<i64> {
    let socket = std::env::var_os("HEPTA_TEST_DELAYED_SCORE").ok_or("missing observer")?;
    let mut stream = UnixStream::connect(socket)?;
    let limit = Some(Duration::from_secs(3));
    stream.set_read_timeout(limit)?;
    stream.set_write_timeout(limit)?;
    stream.write_all(&[code, index, action])?;
    stream.write_all(&detail.to_le_bytes())?;
    stream.shutdown(std::net::Shutdown::Write)?;
    let mut header = [0u8; 2];
    stream.read_exact(&mut header)?;
    if header != [code, index] {
        return Err("out-of-sequence observation".into());
    }
    let mut data = [0u8; 8];
    stream.read_exact(&mut data)?;
    Ok(i64::from_le_bytes(data))
}

fn exchange(frame: [u8; 4]) -> TestResult<u8> {
    let [code, index, first, second] = frame;
    let n = transact(code, index, first, i64::from(second))?;
    Ok(u8::try_from(n)?)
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
        "extra-0-read" => 8,
        "extra-0-abstain" => 9,
        "extra-1-read" => 10,
        "extra-1-abstain" => 11,
        "extra-2-read" => 12,
        "extra-2-abstain" => 13,
        _ => return Err("unassigned outcome".into()),
    };
    let a = bit(action)?;
    let mode = observer::ObserverMode::Priced {
        expected: action,
        settle: Arc::new(move || {
            let gain = transact(2, pos, a, 2).map_err(|error| error.to_string())?;
            AgentdTerminalPairV1::priced_score(&fixture::id(action), gain)
                .map_err(|_| "invalid observed price".to_string())
        }),
    };
    let capture = observed_trial(host, control, server, name, action, mode).await?;
    assert_eq!(
        capture.intent.outcome.unit_profile_digest,
        AgentdTerminalPairV1::priced_unit()
    );
    let value = capture.intent.outcome.value.ok_or("terminal value")?;
    assert_eq!(transact(3, pos, a, value.raw())?, 2);
    Ok(capture)
}
