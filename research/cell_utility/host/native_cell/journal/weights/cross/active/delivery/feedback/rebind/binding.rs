// Append to the pinned research configuration, input and prediction helpers.
// The native port is deliberately reconstructed at every publication.
use std::time::Instant;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
enum Command {
    Install {
        generation: u64,
        source: String,
        manifest: String,
        pin: String,
        weights: Option<Vec<u8>>,
    },
    Read {
        generation: u64,
        x: u8,
    },
    Retire {
        generation: u64,
        keep: bool,
    },
}

struct Current {
    index: u64,
    config: NeuronRuntimeConfigV1,
    model: MemoryCellModelPortV1,
    bytes: Vec<u8>,
    reads: usize,
}

fn main() {
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    let mut active: Option<Current> = None;
    let mut held: Option<Vec<u8>> = None;
    let mut last = 0;
    let mut line = Vec::new();
    answer(&mut output, json!("ready"));
    loop {
        line.clear();
        if checked(input.read_until(b'\n', &mut line)) == 0 {
            return;
        }
        assert!(line.len() <= 8192);
        let parse = Instant::now();
        let message: Command = checked(serde_json::from_slice(&line));
        let parse_ns = parse.elapsed().as_nanos();
        match message {
            Command::Retire { generation, keep } => {
                assert!(held.is_none());
                let item = checked(active.take().ok_or("not running"));
                assert_eq!(item.index, generation);
                let size = if keep { item.bytes.len() } else { 0 };
                drop(item.model);
                drop(item.config);
                held = if keep { Some(item.bytes) } else { None };
                answer(&mut output, json!([generation, size]));
            }
            Command::Install {
                generation,
                source,
                manifest,
                pin,
                weights,
            } => {
                assert!(active.is_none() && generation > last);
                let from_cache = weights.is_none();
                let bytes = match weights {
                    Some(raw) => {
                        drop(held.take());
                        raw
                    }
                    None => checked(held.take().ok_or("no retained bytes")),
                };
                assert_eq!(bytes.len(), 986);
                let start = Instant::now();
                let parsed = load(&bytes);
                let config = configuration(&parsed, checked(pin.parse()), generation);
                let build = Instant::now();
                let model = checked(MemoryCellModelPortV1::from_bytes(
                    &bytes,
                    manifest.as_bytes(),
                    &config,
                ));
                assert_eq!(
                    model.source_set_digest(),
                    checked(source.parse::<Digest32>())
                );
                let done = Instant::now();
                let ready = json!({
                    "generation": generation, "cached": u8::from(from_cache),
                    "parse_ns": format!("{parse_ns:020}"),
                    "setup_ns": format!("{:020}", build.duration_since(start).as_nanos()),
                    "native_ns": format!("{:020}", done.duration_since(build).as_nanos()),
                });
                last = generation;
                active = Some(Current {
                    index: generation,
                    config,
                    model,
                    bytes,
                    reads: 0,
                });
                answer(&mut output, ready);
            }
            Command::Read { generation, x } => {
                let Some(item) = active.as_mut().filter(|p| p.index == generation) else {
                    answer(&mut output, json!({"inactive": true}));
                    continue;
                };
                assert!(item.reads < 64);
                item.reads += 1;
                let value = predict(&item.config, &mut item.model, x);
                answer(&mut output, value);
            }
        }
    }
}
