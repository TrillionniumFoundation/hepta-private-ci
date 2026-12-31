mod witness;
fn score(pages: &[Control; 5], cases: &[Case]) {
    let heads: Vec<_> = pages
        .iter()
        .enumerate()
        .map(|(i, c)| c.make(i as u64 + 1, &c.bytes))
        .collect();
    let mut columns: [String; 5] = std::array::from_fn(|_| String::new());
    let mut addresses = String::new();
    for &c in cases {
        let (clash, k) = c.addresses();
        let x = c.basis(clash, k);
        addresses.push((b'0' + if clash { k as u8 } else { 4 }) as char);
        for (i, h) in heads.iter().enumerate() {
            let result = head::forward(h, &x);
            assert_eq!(result, c.oracle(&pages[i]));
            columns[i].push((b'0' + head::decision(result) as u8) as char);
        }
    }
    println!("{}", json!({"modes":columns,"addresses":addresses}));
}
fn main() {
    let mut raw = vec![];
    std::io::stdin()
        .take(4_000_001)
        .read_to_end(&mut raw)
        .unwrap();
    const S: usize = 71680;
    assert!(raw.len() >= 5 * S && raw.len() <= 4_000_000);
    let detector = head::setup(&raw[4 * S..5 * S]);
    let pages: [Control; 5] = std::array::from_fn(|i| Control::read(&raw[i * S..(i + 1) * S], i));
    let payload = &raw[5 * S..];
    assert_eq!(payload.len() % 13, 0);
    let cases: Vec<_> = payload.chunks_exact(13).map(Case::from).collect();
    let mode = std::env::args().nth(1).unwrap();
    match mode.as_str() {
        "score" => score(&pages, &cases),
        "fork" => println!("{}", journal::fork(&pages)),
        "create" | "cold" => println!(
            "{}",
            journal::run(&pages, &cases, detector, hash(&raw), &mode)
        ),
        _ => panic!(),
    }
}
