// Only for the Linux process meter. Append to a private copy of the test helper.
pub(super) fn emit() {
    CURRENT.with(|pair| {
        let mut out = std::io::stdout().lock();
        for bytes in [&pair.memory, &pair.evidence] {
            out.write_all(&u64::try_from(bytes.len()).unwrap().to_le_bytes())
                .unwrap();
            out.write_all(bytes).unwrap();
        }
        out.flush().unwrap();
    });
}

pub(super) async fn shared(fd: u32, external: bool, start: u64) -> [u64; 10] {
    use std::io::Read;

    let mut file = File::open(format!("/proc/self/fd/{fd}")).unwrap();
    let mut read_image = || {
        let mut header = [0; 8];
        file.read_exact(&mut header).unwrap();
        let len = usize::try_from(u64::from_le_bytes(header)).unwrap();
        assert!((4096..=16 * 1024 * 1024).contains(&len));
        let mut data = vec![0; len];
        file.read_exact(&mut data).unwrap();
        assert!(data.starts_with(b"SQLite format 3\0"));
        data
    };
    let images = Templates {
        memory: read_image(),
        evidence: read_image(),
    };
    let anchor = if external {
        let mut bytes = [0; 32];
        file.read_exact(&mut bytes).unwrap();
        assert_ne!(bytes, [0; 32]);
        Some(bytes)
    } else {
        None
    };
    assert_eq!(file.read(&mut [0]).unwrap(), 0);
    CURRENT.scope(images, super::four(start, anchor)).await
}
