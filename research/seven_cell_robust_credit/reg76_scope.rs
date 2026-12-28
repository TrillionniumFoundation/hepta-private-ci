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

pub(super) async fn shared<F: std::future::Future>(fd: u32, work: F) -> F::Output {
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
    assert_eq!(file.read(&mut [0]).unwrap(), 0);
    CURRENT.scope(images, work).await
}
