// Input has neither labels nor a selector for an edit. Each binary has exactly one bank.
fn main() {
    let bank = Bank::parent();
    let mut bytes = vec![];
    std::io::stdin()
        .take(1500001)
        .read_to_end(&mut bytes)
        .unwrap();
    assert!(bytes.len() >= 12 && bytes.len() <= 1500000 && &bytes[..4] == b"NRP1");
    let n = u32::from_le_bytes(bytes[4..8].try_into().unwrap()) as usize;
    let batches = u32::from_le_bytes(bytes[8..12].try_into().unwrap()) as usize;
    assert!(n <= 100000 && batches <= 12 && 12 + (n + batches * 24) * 12 == bytes.len());
    let queries: Vec<Query> = bytes[12..]
        .chunks_exact(12)
        .map(|b| std::array::from_fn(|k| u16::from_le_bytes([b[2*k], b[2*k+1]])))
        .collect();
    let mut raw = Vec::with_capacity(18 * n);
    for q in &queries[..n] {
        bank.follow(q).emit(&mut raw);
    }
    let mut audit = vec![];
    for (batch, qs) in queries[n..].chunks_exact(24).enumerate() {
        let out = actual(&bank, qs, batch as u32);
        audit.push(out);
        for name in ["journal","binding","witness"] {
            std::fs::remove_file(format!("{}.{name}",bank.age)).unwrap();
        }
    }
    let report = json!({"queries":n, "input":digest(&bytes).to_string(),
        "bank":bank.weights.to_string(),"age":bank.age,"bytes":bank.packed,
        "numeric":digest(&raw).to_string(),"formal":audit,
        "authority":"DENY_ALL", "external_actions":0});
    std::io::Write::write_all(&mut std::io::stdout(),&raw).unwrap();
    println!("{}",report);
}
