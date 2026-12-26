// The Python host verifies the snapshot's lineage, version and commit pointer.
// Rust owns the model numerics, gate and memo. No service authorization here.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Image {
    p: [u64; 6],
    cells: Vec<(u64, [u8; 6])>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Invoke {
    encoder: String,
    weights: Vec<[Vec<i64>; 2]>,
    bits: Vec<u64>,
    labels: Option<Vec<u8>>,
    image: Image,
}

fn restore(s: &mut Scope<'_>, image: Image) -> ResultOf<()> {
    let p = image.p.map(f64::from_bits);
    if p.iter().any(|v| !v.is_finite() || *v <= 0.0 || *v > 1.0)
        || (p.iter().sum::<f64>() - 1.0).abs() > 1e-12
        || image.cells.len() > CAPACITY
    {
        return Err("bad image".into());
    }
    s.p = p;
    let mut last = None;
    for (key, decisions) in image.cells {
        let j = index(key);
        if last.is_some_and(|i| i >= j) || decisions.iter().any(|&d| d > 2) {
            return Err("bad memo order or decision".into());
        }
        last = Some(j);
        s.table[j] = Slot {
            key,
            decisions,
            valid: true,
        };
        s.occupied += 1;
    }
    Ok(())
}

fn save(s: &Scope<'_>) -> Value {
    let cells: Vec<_> = s
        .table
        .iter()
        .filter(|v| v.valid)
        .map(|v| (v.key, v.decisions))
        .collect();
    json!({"p":s.p.map(f64::to_bits),"cells":cells})
}

fn view(s: &Score) -> (usize, [i64; 2], String) {
    (s.id, s.logits, s.digest.to_string())
}

fn execute(req: Invoke, withdraw: bool) -> ResultOf<Value> {
    if !(1..=1024).contains(&req.bits.len()) || req.weights.len() != 8 {
        return Err("input size".into());
    }
    let bank = Bank::build(&Packet {
        encoder: req.encoder,
        weights: req.weights,
        tasks: vec![],
    })?;
    let mut owner = Owner::new(bank.encoder, bank.generation, Identity)?;
    let mut rows = Vec::with_capacity(req.bits.len());
    for (i, bits) in req.bits.into_iter().enumerate() {
        // Exactly one fresh encoded invocation per row in each new process.
        let cache = bank.encode(&mut owner, i, bits, &bank.ids)?;
        rows.push(Row {
            i,
            bits,
            choice: usize::MAX,
            cache,
        });
    }
    let mut rt = Runtime::default();
    let ticket = rt.install(1, &bank, Source::Cache, Method::Memo)?;
    if withdraw {
        rt.withdraw(ticket)?;
        if rt.install(2, &bank, Source::Cache, Method::Memo).is_ok() {
            return Err("missing volatile tombstone".into());
        }
        return Ok(json!({"volatile_reinstall_denied":true}));
    }
    restore(rt.loaded.as_mut().ok_or("missing scope")?, req.image)?;
    let mut out = vec![
        Score {
            id: 0,
            logits: [0; 2],
            digest: bank.encoder
        };
        rows.len()
    ];
    rt.serve(ticket, &rows, &mut out)?;
    let served: Vec<_> = out.iter().map(view).collect();
    let mut result = json!({"served":served, "encodes":rows.len()});
    if let Some(labels) = req.labels {
        let (tr, next) = rt.finish(ticket, &labels)?;
        result["image"] = save(rt.current(next)?);
        result["errors"] = json!(tr.errors);
        result["before"] = json!(tr.before.map(f64::to_bits));
        result["pick"] = json!(tr.pick);
    }
    result["calls"] = json!(rt.costs.calls);
    result["hits"] = json!(rt.costs.hits);
    result["misses"] = json!(rt.costs.misses);
    result["collisions"] = json!(rt.costs.collisions);
    Ok(result)
}

// Untimed full eight-head reference, independent of snapshot restore.
fn oracle(p: Packet) -> ResultOf<Value> {
    let bank = Bank::build(&p)?;
    let mut owner = Owner::new(bank.encoder, bank.generation, Identity)?;
    let stream = prepare(&p, &bank, &mut owner)?;
    let mut reference = Vec::new();
    for b in &stream.blocks {
        let pick = winner(&b.before);
        let served: Vec<_> = stream.rows[b.start..b.end]
            .iter()
            .map(|r| view(&stream.reference[r.i][SIX[r.role()][pick]]))
            .collect();
        let mut after = b.before;
        update(&mut after, &b.errors, b.end - b.start);
        reference.push(
            json!({"before":b.before.map(f64::to_bits),"after":after.map(f64::to_bits),
            "errors":b.errors,"pick":pick,"served":served}),
        );
    }
    Ok(json!(reference))
}

fn main() -> ResultOf<()> {
    const CAP: u64 = 16 * 1024 * 1024;
    let mut bytes = Vec::new();
    std::io::stdin().take(CAP + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > CAP {
        return Err("input cap".into());
    }
    let output = match std::env::args().nth(1).as_deref() {
        Some("oracle") => oracle(serde_json::from_slice(&bytes)?)?,
        Some("volatile-withdraw") => execute(serde_json::from_slice(&bytes)?, true)?,
        None => execute(serde_json::from_slice(&bytes)?, false)?,
        _ => return Err("unknown command".into()),
    };
    serde_json::to_writer(std::io::stdout(), &output)?;
    Ok(())
}
