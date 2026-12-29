//! Linux adapter for the G17A development fixture. No network or Cargo dependencies.
#![forbid(unsafe_code)]

mod g17a;

use g17a::{ranking, Checked, Digest, Pins, RankOnly, BODY_LEN, MANIFEST_LEN, OFFSET_LEN, ROWS};
use std::fs::{File, OpenOptions};
use std::io::{Read, Write};
use std::process::{Command, Stdio};

const CASES: usize = 271;

fn digest(value: &str) -> Checked<Digest> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
    {
        return Err("expected lowercase SHA-256");
    }
    let mut output = [0; 32];
    for (i, byte) in output.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&value[2 * i..2 * i + 2], 16).map_err(|_| "hex")?;
    }
    Ok(output)
}

fn hex(input: Digest) -> String {
    let mut out = String::with_capacity(64);
    for b in input {
        out.push_str(&format!("{b:02x}"));
    }
    out
}

fn sha256(bytes: &[u8]) -> Checked<Digest> {
    let mut child = Command::new("/usr/bin/sha256sum")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .map_err(|_| "start system sha256sum")?;
    let sent = child.stdin.take().ok_or("digest pipe")?.write_all(bytes);
    let result = child.wait_with_output().map_err(|_| "digest wait")?;
    if sent.is_err() || !result.status.success() {
        return Err("system sha256sum failed");
    }
    let text = std::str::from_utf8(&result.stdout).map_err(|_| "digest encoding")?;
    digest(text.split_whitespace().next().ok_or("missing digest")?)
}

fn read_bytes(path: &str, n: usize) -> Checked<Vec<u8>> {
    let mut bytes = Vec::with_capacity(n);
    File::open(path)
        .map_err(|_| "open input")?
        .take((n + 1) as u64)
        .read_to_end(&mut bytes)
        .map_err(|_| "read input")?;
    if bytes.len() != n {
        return Err("input length");
    }
    Ok(bytes)
}

fn score_digest(values: &[[i32; 3]]) -> Checked<String> {
    let triples: Vec<_> = values
        .iter()
        .map(|[a, b, c]| format!("[{a},{b},{c}]"))
        .collect();
    let wire = format!("[{}]\n", triples.join(","));
    Ok(hex(sha256(wire.as_bytes())?))
}

fn run(args: &[String]) -> Checked<()> {
    let full = match (args.first().map(String::as_str), args.len()) {
        (Some("TOP1"), 6) => false,
        (Some("RESTORE"), 8) => true,
        _ => return Err("TOP1|RESTORE MANIFEST_SHA RAW_SHA MANIFEST BODY FEATURES [OFFSET OUT]"),
    };
    let pins = Pins {
        manifest: digest(&args[1])?,
        original: digest(&args[2])?,
    };
    let header = read_bytes(&args[3], MANIFEST_LEN)?;
    let body = read_bytes(&args[4], BODY_LEN)?;
    let rank = RankOnly::decode(pins, &header, &body, sha256)?;
    let input = read_bytes(&args[5], ROWS * CASES)?;
    let restored = if full {
        Some(rank.restore(&read_bytes(&args[6], OFFSET_LEN)?)?)
    } else {
        None
    };
    let mut choices = Vec::with_capacity(CASES);
    let mut orders = Vec::with_capacity(3 * CASES);
    let mut relative = Vec::with_capacity(CASES);
    let mut absolute = Vec::new();
    let mut ties = 0;
    let mut maximum = 0;
    for bytes in input.chunks_exact(ROWS) {
        let mut row = [0; ROWS];
        for (item, &b) in row.iter_mut().zip(bytes) {
            *item = b as i8;
        }
        let view = rank.rank(&row)?;
        let [first, second, _] = view.order;
        if view.relative[first as usize] == view.relative[second as usize] {
            ties += 1;
        }
        for value in view.relative {
            maximum = maximum.max(value.abs());
        }
        if let Some(model) = &restored {
            let scores = model.scores(&row)?;
            if scores.map(|x| x - scores[0]) != view.relative || ranking(scores) != view.order {
                return Err("relative/absolute disagreement");
            }
            absolute.push(scores);
        }
        relative.push(view.relative);
        choices.push(view.top1());
        orders.extend_from_slice(&view.order);
    }
    let picked = hex(sha256(&choices)?);
    let ordered = hex(sha256(&orders)?);
    let differences = score_digest(&relative)?;
    let features = hex(sha256(&input)?);
    let body_hash = hex(sha256(&body)?);
    let (matrix, scores) = if let Some(model) = restored {
        let summary = score_digest(&absolute)?;
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&args[7])
            .map_err(|_| "output must be new")?;
        file.write_all(model.original()).map_err(|_| "output")?;
        file.sync_all().map_err(|_| "output sync")?;
        (hex(pins.original), summary)
    } else {
        ("none".to_owned(), "none".to_owned())
    };
    println!(
        "G17A mode={} layout={} observations={} ties={} largest_observed={} \
         manifest={} body={} offset={} features={} choices={} ordered={} relative={} \
         matrix={} scores={} original_verified={} production=false",
        args[0],
        rank.layout(),
        choices.len(),
        ties,
        maximum,
        args[1],
        body_hash,
        hex(rank.offset_digest()),
        features,
        picked,
        ordered,
        differences,
        matrix,
        scores,
        full
    );
    Ok(())
}

fn main() {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    if let Err(reason) = run(&args) {
        eprintln!("G17A: {reason}");
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests;
