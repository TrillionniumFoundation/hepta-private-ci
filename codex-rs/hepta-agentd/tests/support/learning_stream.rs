//! Confirm an acquisition in the signed test host before returning any suffix.
//! Queries carry only a row number and the next exclusive prefix endpoint.
use super::*;

const BATCH: &str = "HEPTA_TEST_PAID_BATCH";
const ROWS: u8 = 21;

#[derive(Clone, Copy)]
enum Mode {
    Full,
    Fixed,
    Dynamic,
}

impl Mode {
    fn name(self) -> &'static str {
        match self {
            Self::Full => "full",
            Self::Fixed => "fixed",
            Self::Dynamic => "dynamic",
        }
    }
}

fn transmit(peer: &mut UnixStream, index: u8, values: Option<&[u8]>) -> TestResult<(usize, usize)> {
    peer.write_all(&[2, index, u8::from(values.is_some())])?;
    let mut sent = 0;
    let mut rounds = 0;
    loop {
        let mut request = [0; 3];
        peer.read_exact(&mut request)?;
        let [tag, row, end] = request;
        if row != index {
            return Err("wrong public row".into());
        }
        if tag == 4 {
            let classes = if index < 42 { 3 } else { 2 };
            if end >= classes || (values.is_some() && sent == 0) {
                return Err("invalid final decision".into());
            }
            peer.write_all(&[6, row, end])?;
            peer.shutdown(std::net::Shutdown::Write)?;
            assert_eq!(peer.read(&mut [0_u8; 1])?, 0);
            return Ok((sent, rounds));
        }
        let payload = values.ok_or("no acknowledged purchase")?;
        let stop = usize::from(end);
        if tag != 3 || stop <= sent || stop > payload.len() {
            return Err("invalid byte interval".into());
        }
        let mut frame = vec![5, row, end];
        frame.extend_from_slice(&payload[sent..stop]);
        peer.write_all(&frame)?;
        sent = stop;
        rounds += 1;
    }
}

fn frame_test(mode: Mode) -> TestResult<()> {
    let (mut client, mut server) = UnixStream::pair()?;
    let endpoints: &[u8] = match mode {
        Mode::Full => &[4],
        Mode::Fixed => &[2, 4],
        Mode::Dynamic => &[1, 3],
    };
    let mut expected = vec![2, 0, 1];
    let payload = [51, 52, 53, 54];
    let mut offset = 0;
    for &end in endpoints {
        client.write_all(&[3, 0, end])?;
        expected.extend_from_slice(&[5, 0, end]);
        expected.extend_from_slice(&payload[offset..usize::from(end)]);
        offset = usize::from(end);
    }
    client.write_all(&[4, 0, 1])?;
    client.shutdown(std::net::Shutdown::Write)?;
    expected.extend_from_slice(&[6, 0, 1]);
    assert_eq!(
        transmit(&mut server, 0, Some(&payload))?,
        (offset, endpoints.len())
    );
    let mut observed = Vec::new();
    client.read_to_end(&mut observed)?;
    assert_eq!(observed, expected);
    Ok(())
}

#[test]
fn refuses_unpaid_repeated_and_invalid_segments() -> TestResult<()> {
    for (requests, data) in [
        (vec![3, 0, 1], None),
        (vec![3, 0, 1, 3, 0, 1], Some(&[31, 32][..])),
        (vec![3, 1, 1], Some(&[31, 32][..])),
        (vec![3, 0, 3], Some(&[31, 32][..])),
    ] {
        let (mut client, mut server) = UnixStream::pair()?;
        client.write_all(&requests)?;
        client.shutdown(std::net::Shutdown::Write)?;
        assert!(transmit(&mut server, 0, data).is_err());
        drop(server);
        let mut observed = Vec::new();
        client.read_to_end(&mut observed)?;
        let mut expected = vec![2, 0, u8::from(data.is_some())];
        if requests.len() == 6 {
            expected.extend_from_slice(&[5, 0, 1, 31]);
        }
        assert_eq!(observed, expected);
    }
    Ok(())
}

const SCHEDULE_SHA: &str = "84aeb4a4388e9581fda06d52789f75f20f531cdabac3c694253097a24743c66e";

fn schedule(root: &Path, mode: Mode, group: u8) -> TestResult<Option<Vec<usize>>> {
    let Some(version) = std::env::var_os("HEPTA_TEST_PAID_PROTOCOL") else {
        return Ok(None);
    };
    if version != "shared-v1" {
        return Err("unknown test protocol".into());
    }
    let raw = std::fs::read(root.join("schedule.json"))?;
    if Sha256Digest::for_bytes(&raw).as_str() != SCHEDULE_SHA {
        return Err("unexpected schedule".into());
    }
    let data: serde_json::Value = serde_json::from_slice(&raw)?;
    let (name, width) = if group < 2 {
        ("wheat-seeds", 4)
    } else {
        ("sonar", 30)
    };
    let endpoints: Vec<usize> =
        serde_json::from_value(data["choices"][name]["rules"]["4"][mode.name()].clone())?;
    if endpoints.first().copied().unwrap_or(0) == 0
        || endpoints.last() != Some(&width)
        || endpoints.windows(2).any(|pair| pair[0] >= pair[1])
    {
        return Err("invalid segment order".into());
    }
    Ok(Some(endpoints))
}

fn compact(
    peer: &mut UnixStream,
    index: u8,
    values: Option<&[u8]>,
    ends: &[usize],
) -> TestResult<(usize, usize)> {
    let mut frame = vec![2, index, u8::from(values.is_some())];
    let mut used = 0;
    let mut rounds = 0;
    if let Some(data) = values {
        used = *ends.first().ok_or("no first section")?;
        frame.extend_from_slice(data.get(..used).ok_or("first section")?);
        rounds = 1;
    }
    peer.write_all(&frame)?;
    loop {
        let mut tag = [0];
        peer.read_exact(&mut tag)?;
        match tag[0] {
            3 => {
                let data = values.ok_or("no purchase")?;
                let next = *ends.get(rounds).ok_or("no further section")?;
                if next <= used || next > data.len() {
                    return Err("invalid next section".into());
                }
                peer.write_all(&data[used..next])?;
                used = next;
                rounds += 1;
            }
            4 => {
                let mut reply = [0; 2];
                peer.read_exact(&mut reply)?;
                let classes = if index < 42 { 3 } else { 2 };
                if reply[0] != index || reply[1] >= classes {
                    return Err("wrong final row or class".into());
                }
                peer.write_all(&[6, index, reply[1]])?;
                peer.shutdown(std::net::Shutdown::Write)?;
                assert_eq!(peer.read(&mut [0_u8; 1])?, 0);
                return Ok((used, rounds));
            }
            _ => return Err("bad request tag".into()),
        }
    }
}

#[test]
fn shared_schedule_frame_and_boundaries() -> TestResult<()> {
    let (mut client, mut server) = UnixStream::pair()?;
    client.write_all(&[3, 4, 0, 2])?;
    client.shutdown(std::net::Shutdown::Write)?;
    assert_eq!(
        compact(&mut server, 0, Some(&[37, 38, 39, 40]), &[1, 3, 4])?,
        (3, 2)
    );
    let mut data = Vec::new();
    client.read_to_end(&mut data)?;
    assert_eq!(data, vec![2, 0, 1, 37, 38, 39, 6, 0, 2]);
    for (request, payload) in [
        (vec![3], None),
        (vec![3], Some(&[77][..])),
        (vec![4, 1, 0], Some(&[77][..])),
        (vec![4, 0, 3], Some(&[77][..])),
    ] {
        let (mut client, mut server) = UnixStream::pair()?;
        client.write_all(&request)?;
        client.shutdown(std::net::Shutdown::Write)?;
        assert!(compact(&mut server, 0, payload, &[1]).is_err());
        drop(server);
        let mut seen = Vec::new();
        client.read_to_end(&mut seen)?;
        let expected = if payload.is_some() {
            vec![2, 0, 1, 77]
        } else {
            vec![2, 0, 0]
        };
        assert_eq!(seen, expected);
    }
    Ok(())
}

async fn rows(root: &Path, mode: Mode, group: u8) -> TestResult<()> {
    let endpoints = schedule(root, mode, group)?;
    let binary = std::fs::read(root.join("public-store.bin"))?;
    assert_eq!(binary.len(), 42 * 4 + 42 * 30);
    let server = responses::start_mock_server().await;
    let mut host =
        host::DriverHost::start_configured(&server.uri(), ROWS + 1, |config, _, _| Ok(config))
            .await?;
    let mut control = DurableInferenceControl::open(host.root.path().join("paid"), 128)?;
    let first = trial(
        &mut host,
        &mut control,
        &server,
        "capture-first",
        "read",
        "read",
    )
    .await?;
    let mut sequence = first.append.sequence;
    for i in 0..ROWS {
        let index = group * ROWS + i;
        let mut peer = UnixStream::connect(root.join(mode.name()))?;
        let deadline = Some(Duration::from_secs(5));
        peer.set_read_timeout(deadline)?;
        peer.set_write_timeout(deadline)?;
        peer.write_all(&[1, index])?;
        let mut ans = [0; 2];
        peer.read_exact(&mut ans)?;
        if ans[0] != index || ans[1] > 1 {
            return Err("invalid order".into());
        }
        let action = if ans[1] == 1 { "read" } else { "abstain" };
        let capture = trial(
            &mut host,
            &mut control,
            &server,
            &format!("paid-{index}"),
            action,
            action,
        )
        .await?;
        assert_eq!(capture.intent.outcome.value, Some(FixedQ32::ONE));
        assert_eq!(capture.append.sequence, sequence.next()?.next()?);
        sequence = capture.append.sequence;
        assert_eq!(host.records().await?.len(), 2 * (usize::from(i) + 2));
        let row = usize::from(index);
        let (offset, width) = if index < 42 {
            (row * 4, 4)
        } else {
            (168 + (row - 42) * 30, 30)
        };
        let allowed = (ans[1] == 1).then(|| &binary[offset..offset + width]);
        let (sent, rounds) = if let Some(ends) = &endpoints {
            compact(&mut peer, index, allowed, ends)?
        } else {
            transmit(&mut peer, index, allowed)?
        };
        assert!(rounds <= sent && sent <= width);
        assert_eq!(sent > 0, allowed.is_some());
    }
    host.shutdown().await;
    Ok(())
}

async fn exercise_mode(mode: Mode) -> TestResult<()> {
    let Some(root) = std::env::var_os("HEPTA_TEST_PAID_HOST") else {
        return frame_test(mode);
    };
    if let Some(batch) = std::env::var_os(BATCH) {
        let group: u8 = batch.to_str().ok_or("test batch")?.parse()?;
        assert!(group < 4);
        return rows(Path::new(&root), mode, group).await;
    }
    let name = mode.name();
    let test = format!("learning_fit::stream::paid_{name}");
    for group in 0..4 {
        let process = std::process::Command::new(std::env::current_exe()?)
            .env(BATCH, group.to_string())
            .args(["--exact", &test, "--nocapture"])
            .status()?;
        assert!(process.success());
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn paid_full() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_mode(Mode::Full))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn paid_fixed() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_mode(Mode::Fixed))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn paid_dynamic() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_mode(Mode::Dynamic))
        .await
}
