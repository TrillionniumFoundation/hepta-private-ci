
// Linux only. The parent is a checked test driver, not a source of owner state.
#[cfg(target_os = "linux")]
mod reg130 {
    use super::*;
    use rustix::fs::SealFlags;
    use std::io::Read;

    const MAGIC: &[u8; 8] = b"HP130v1\0";
    const LIMIT: usize = 16 * 1024 * 1024;

    fn encode(pair: &Templates, nonce: Digest32) -> Vec<u8> {
        assert!(!nonce.is_zero() && !pair.frontier.is_zero());
        let mut raw = Vec::with_capacity(pair.memory.len() + pair.evidence.len() + 88);
        raw.extend_from_slice(MAGIC);
        raw.extend_from_slice(nonce.as_array());
        for image in [&pair.memory, &pair.evidence] {
            assert!((4096..=LIMIT).contains(&image.len()));
            raw.extend_from_slice(&u64::try_from(image.len()).unwrap().to_le_bytes());
            raw.extend_from_slice(image);
        }
        raw.extend_from_slice(pair.frontier.as_array());
        raw
    }

    fn take<'a>(rest: &mut &'a [u8], n: usize) -> Option<&'a [u8]> {
        let (data, tail) = rest.split_at_checked(n)?;
        *rest = tail;
        Some(data)
    }

    fn image(rest: &mut &[u8]) -> Option<Vec<u8>> {
        let len = usize::try_from(u64::from_le_bytes(take(rest, 8)?.try_into().ok()?)).ok()?;
        if !(4096..=LIMIT).contains(&len) {
            return None;
        }
        let b = take(rest, len)?;
        b.starts_with(b"SQLite format 3\0").then(|| b.to_vec())
    }

    fn decode(mut raw: &[u8], nonce: Digest32, digest: Digest32) -> Option<Templates> {
        if nonce.is_zero() || Digest32::of_bytes(raw) != digest
            || take(&mut raw, 8)? != MAGIC || take(&mut raw, 32)? != nonce.as_array()
        {
            return None;
        }
        let memory = image(&mut raw)?;
        let evidence = image(&mut raw)?;
        let frontier = Digest32::from_array(raw.try_into().ok()?);
        (!frontier.is_zero()).then_some(Templates { memory, evidence, frontier })
    }

    pub(super) fn receive() -> Option<Templates> {
        let value = std::env::var_os("HEPTA_REG130_RX")?;
        assert_eq!(std::env::var("HEPTA_PUBLISHED_TEST_BLANKS").unwrap(), "1");
        assert_eq!(std::env::var("HEPTA_PUBLISHED_TEST_PAIR").unwrap(), "1");
        assert!(std::env::var_os("HEPTA_PUBLISHED_TEST_SAMPLE").is_some());
        assert!(std::env::var_os("HEPTA_REG130_TX").is_none());
        let mut words = value.to_str().unwrap().split_ascii_whitespace();
        let pid: u32 = words.next().unwrap().parse().unwrap();
        let fd: u32 = words.next().unwrap().parse().unwrap();
        let nonce: Digest32 = words.next().unwrap().parse().unwrap();
        let digest: Digest32 = words.next().unwrap().parse().unwrap();
        assert!(pid > 1 && fd > 2 && words.next().is_none());
        let file = File::open(format!("/proc/{pid}/fd/{fd}")).expect("sealed ownerless file");
        let flags = rustix::fs::fcntl_get_seals(&file).expect("memfd seals");
        assert!(flags.contains(SealFlags::SEAL | SealFlags::GROW | SealFlags::SHRINK | SealFlags::WRITE));
        let len = usize::try_from(file.metadata().unwrap().len()).unwrap();
        assert!((8280..=2 * LIMIT + 88).contains(&len));
        let mut raw = Vec::with_capacity(len);
        file.take(u64::try_from(len + 1).unwrap()).read_to_end(&mut raw).unwrap();
        assert_eq!(len, raw.len());
        let pair = decode(&raw, nonce, digest).expect("bad sealed transport");
        println!("REG130_RECEIVED {nonce} {digest}");
        Some(pair)
    }

    #[tokio::test]
    async fn fresh_batch_transport() {
        assert!(std::env::var_os("HEPTA_REG130_RX").is_none());
        assert!(std::env::var_os("HEPTA_PUBLISHED_TEST_SAMPLE").is_none());
        let tx = std::env::var_os("HEPTA_REG130_TX");
        // Use the very same migrations, pool limits and initial frontier as arm R.
        codex_state::SqliteConfig::with_serial_evidence_pools(run(async {
            CURRENT.with(|pair| {
                if let Some(spec) = tx {
                    let (fd, token) = spec.to_str().unwrap().split_once(' ').unwrap();
                    let fd: u32 = fd.parse().unwrap();
                    let nonce: Digest32 = token.parse().unwrap();
                    assert!(fd > 2);
                    let mut out = OpenOptions::new().write(true)
                        .open(format!("/proc/self/fd/{fd}")).unwrap();
                    assert_eq!(out.metadata().unwrap().len(), 0);
                    assert!(rustix::fs::fcntl_get_seals(&out).unwrap().is_empty());
                    let raw = encode(pair, nonce);
                    out.write_all(&raw).unwrap();
                    out.sync_all().unwrap();
                    let digest = Digest32::of_bytes(&raw);
                    println!("REG130_GENERATED {nonce} {digest}");
                } else {
                    // Package regression: no caller-supplied fd, path or bytes.
                    let n = Digest32::of_bytes(b"roundtrip");
                    let mut raw = encode(pair, n);
                    let h = Digest32::of_bytes(&raw);
                    let got = decode(&raw, n, h).unwrap();
                    assert_eq!(got.memory, pair.memory);
                    assert_eq!(got.evidence, pair.evidence);
                    assert_eq!(got.frontier, pair.frontier);
                    assert!(decode(&raw, Digest32::ZERO, h).is_none());
                    assert!(decode(&raw, n, Digest32::ZERO).is_none());
                    raw.push(1);
                    assert!(decode(&raw, n, Digest32::of_bytes(&raw)).is_none());
                    raw.truncate(raw.len() - 33);
                    assert!(decode(&raw, n, Digest32::of_bytes(&raw)).is_none());
                }
            });
        })).await;
    }
}
