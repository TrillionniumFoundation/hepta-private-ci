//! Exercise only the public PFT parameter shard codec, verifier and file APIs.
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use std::fs::File;
use std::io::{Cursor, Read, Seek, SeekFrom};
use std::path::Path;

const LIMIT: usize = 64 * 1024 * 1024;
type Enc = PftParameterEncodingV1;
type Source = PftParameterShardV1;
type Spec = PftParameterShardSpecV1;
type Binding = PftBoundaryBindingV1;
type Error = PftParameterShardErrorV1;
type Disk = PftParameterShardStorageErrorV1;
fn d(v: &str) -> Digest32 {
    Digest32::of_bytes(v.as_bytes())
}
fn entry(i: u32, n: usize, h: Digest32, layout: &str) -> Source {
    assert_eq!(n % 4, 0);
    Source {
        spec: Spec {
            owner: i,
            parameters: (n / 4) as u64,
            encoding: Enc::Float32LittleEndian,
            layout_digest: d(layout),
        },
        bytes_digest: h,
    }
}
fn bind(s: &[Source], kind: &str, graph: Digest32, full: Digest32) -> Binding {
    let mut layout = format!("HCSN.fit.v1/{kind}/le-f32/{graph}");
    for r in s {
        layout.push_str(&format!(
            "/{}/{}/{}",
            r.spec.owner, r.spec.layout_digest, r.spec.parameters
        ));
    }
    // Offline shape fixtures. No optimizer job, publication or training claim.
    Binding {
        operation_id: StableId::new("offline.bytes").unwrap(),
        request_digest: d("fixture.request"),
        training_code_digest: d("fixture.no_training"),
        runtime_tuple_digest: d("fixture.cpu"),
        graph_digest: graph,
        variable_metric_digest: d("fixture.variables"),
        residual_metric_digest: d("fixture.residual"),
        variable_layout_digest: d(&layout),
        batch_measure_digest: d("fixture.empty"),
        base_checkpoint_digest: full,
        dataset_digest: d("fixture.no_dataset"),
        boundary_digest: d("fixture.no_boundary"),
        target_generation: Generation::new(1).unwrap(),
        outer_step_budget: 1,
        logical_owners: s.len() as u32,
        trainable_parameters: s.iter().map(|x| x.spec.parameters).sum(),
    }
}
fn specs(s: &[Source]) -> Vec<Spec> {
    s.iter().map(|x| x.spec.clone()).collect()
}
fn verify<R: Read>(
    b: &Binding,
    s: &[Source],
    m: &[u8],
    r: &mut [R],
) -> Result<VerifiedPftParameterShardsV1, Error> {
    let mut readers = r
        .iter_mut()
        .enumerate()
        .map(|(i, x)| PftParameterShardReaderV1 {
            owner: i as u32,
            reader: x,
        })
        .collect::<Vec<_>>();
    verify_pft_parameter_shards_v1(b, &specs(s), m, &mut readers)
}
fn compact(
    parts: &[&[u8]],
    keys: &[&str],
    kind: &str,
    graph: Digest32,
    full: Digest32,
) -> LoadedPftParameterShardsV1 {
    let s = parts
        .iter()
        .enumerate()
        .map(|(i, x)| {
            entry(
                i as u32,
                x.len(),
                Digest32::of_bytes(x),
                &format!(
                    "HCSN.fit.v1/{kind}/le-f32/{graph}/{}/{}",
                    keys[i],
                    x.len() / 4
                ),
            )
        })
        .collect::<Vec<_>>();
    let b = bind(&s, kind, graph, full);
    let m = encode_pft_parameter_shards_v1(&b, &s).unwrap();
    let spec = specs(&s);
    assert_eq!(decode_pft_parameter_shards_v1(&b, &spec, &m).unwrap(), s);
    let mut damaged = parts[0].to_vec();
    damaged[0] ^= 1;
    let mut corrupted = parts.to_vec();
    corrupted[0] = &damaged;
    assert!(matches!(
        verify(&b, &s, &m, &mut corrupted),
        Err(Error::PayloadMismatch)
    ));
    let mut short = parts[1..].to_vec();
    assert!(matches!(
        verify(&b, &s, &m, &mut short),
        Err(Error::ReaderCoverage)
    ));
    let mut swapped = spec.clone();
    swapped.swap(0, 1);
    assert!(matches!(
        decode_pft_parameter_shards_v1(&b, &swapped, &m),
        Err(Error::LayoutMismatch)
    ));
    for field in 0..4 {
        let mut wrong = b.clone();
        match field {
            0 => wrong.graph_digest = d("other.graph"),
            1 => wrong.base_checkpoint_digest = d("other.base"),
            2 => wrong.variable_layout_digest = d("other.layout"),
            _ => wrong.target_generation = Generation::new(2).unwrap(),
        }
        assert!(matches!(
            decode_pft_parameter_shards_v1(&wrong, &spec, &m),
            Err(Error::BindingMismatch)
        ));
    }
    let verified = verify(&b, &s, &m, &mut parts.to_vec()).unwrap();
    let size = parts.iter().map(|x| x.len() as u64).sum::<u64>();
    let paths = (0..s.len())
        .map(|i| format!("retained-{kind}-{i}"))
        .collect::<Vec<_>>();
    let files = paths
        .iter()
        .map(|x| CreateOnlyArtifactFile::create(x).unwrap())
        .collect();
    let receipt = retain_pft_parameter_shards_v1(&b, &spec, &m, parts, files).unwrap();
    assert_eq!(verified.manifest_digest(), receipt.manifest_digest);
    let reopen = || paths.iter().map(|x| File::open(x).unwrap()).collect();
    assert!(matches!(
        load_pft_parameter_shards_v1(&b, &spec, &m, &receipt, reopen(), size - 1),
        Err(Disk::TotalPayloadCapacity)
    ));
    let mut wrong = b.clone();
    wrong.training_code_digest = d("other.code");
    // The wire checks only graph/base/layout/generation/counts. The retained
    // receipt additionally binds the complete expected job.
    assert!(decode_pft_parameter_shards_v1(&wrong, &spec, &m).is_ok());
    assert!(matches!(
        load_pft_parameter_shards_v1(&wrong, &spec, &m, &receipt, reopen(), size),
        Err(Disk::ReceiptMismatch)
    ));
    let loaded = load_pft_parameter_shards_v1(&b, &spec, &m, &receipt, reopen(), size).unwrap();
    assert_eq!(loaded.payloads().len(), parts.len());
    for (a, b) in loaded.payloads().iter().zip(parts) {
        assert_eq!(a.as_slice(), *b);
    }
    let hex = m
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    println!(
        "{kind} {} {} {} {} {}",
        s.len(),
        size,
        b.variable_layout_digest,
        receipt.manifest_digest,
        hex
    );
    loaded
}

fn raw(path: &Path, meta: &str, graph: Digest32, full: Digest32) {
    let size = path.metadata().unwrap().len() as usize;
    let s = meta
        .lines()
        .enumerate()
        .map(|(i, x)| {
            let n = (size - i * LIMIT).min(LIMIT);
            entry(
                i as u32,
                n,
                x.parse().unwrap(),
                &format!("HCSN.fit.v1/full/le-f32/{graph}/{}/{}", i * LIMIT, n),
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(s.len(), size.div_ceil(LIMIT));
    let b = bind(&s, "full", graph, full);
    let m = encode_pft_parameter_shards_v1(&b, &s);
    if s.len() > 16 {
        assert_eq!(m.unwrap_err(), Error::BindingMismatch);
        println!("full {} binding_mismatch", s.len());
    } else {
        let m = m.unwrap();
        let mut files = s
            .iter()
            .enumerate()
            .map(|(i, x)| {
                let mut f = File::open(path).unwrap();
                f.seek(SeekFrom::Start((LIMIT * i) as u64)).unwrap();
                f.take(x.spec.parameters * 4)
            })
            .collect::<Vec<_>>();
        let checked = verify(&b, &s, &m, &mut files).unwrap();
        println!("full {} verified {}", s.len(), checked.manifest_digest());
    }
    // Pure capacity controls. No payload or publication is manufactured.
    let sample = entry(0, LIMIT, d("arithmetic.only"), "shape");
    let mut shapes = (0..16)
        .map(|i| {
            let mut x = sample.clone();
            x.spec.owner = i;
            x
        })
        .collect::<Vec<_>>();
    assert!(encode_pft_parameter_shards_v1(&bind(&shapes, "limit", graph, full), &shapes).is_ok());
    shapes[0].spec.parameters += 1;
    assert_eq!(
        encode_pft_parameter_shards_v1(&bind(&shapes, "limit", graph, full), &shapes).unwrap_err(),
        Error::InvalidManifest
    );
}

fn compare(f: &mut File, bytes: &[u8]) {
    let mut source = vec![0; bytes.len()];
    f.read_exact(&mut source).unwrap();
    assert!(source == bytes, "expanded tensor mismatch");
}
fn expand(path: &Path, d: usize, l: usize, loaded: LoadedPftParameterShardsV1) {
    let book = loaded.payloads()[0]
        .chunks_exact(4)
        .map(|x| f32::from_le_bytes(x.try_into().unwrap()))
        .collect::<Vec<_>>();
    let head = &loaded.payloads()[1];
    assert_eq!(book.len(), 4 * d + 1);
    assert_eq!(head.len(), 28 * (d + 1) * 4);
    let mut stream = File::open(path).unwrap();
    let mut bytes = Vec::with_capacity(d * d * 4);
    let basis = |r: usize, c: usize| {
        book[if c == 0 {
            4 * d
        } else {
            ((2 * r + 1) * c) % (4 * d)
        }]
    };
    let phase = |r: usize| {
        if (r * 73 + r * r * 17) % 199 < 99 {
            1_f32
        } else {
            -1_f32
        }
    };
    let gain = ((d as f64).sqrt() / 4.) as f32;
    for r in 0..d {
        for c in 0..32 {
            bytes.extend_from_slice(&(basis(r, c) * phase(r) * gain).to_le_bytes());
        }
    }
    compare(&mut stream, &bytes);
    for layer in 0..l {
        for site in 0..4 {
            bytes.clear();
            let k = 4 * layer + site + 1;
            let mult = [0.25_f32, 0.125, 0.25, 1.][site];
            for i in 0..d {
                let r = (i + d - (17 * k + 1) % d) % d;
                let left = phase((i + d - 13 * k % d) % d);
                for j in 0..d {
                    let c = (j + d - (31 * k + 3) % d) % d;
                    let v = if site == 3 { basis(c, r) } else { basis(r, c) };
                    let out = v * left * phase((j + 7 * k) % d) * mult;
                    bytes.extend_from_slice(&out.to_le_bytes());
                }
            }
            compare(&mut stream, &bytes);
            bytes.clear();
            for j in 0..d {
                let t = (((j + 37 * layer) % d) as f64 + 0.5) / (d as f64);
                let b = match site {
                    1 => -2.5 + 4. * t,
                    2 => 0.25 - 0.5 * t,
                    _ => 0.,
                } as f32;
                bytes.extend_from_slice(&b.to_le_bytes());
            }
            compare(&mut stream, &bytes);
        }
    }
    compare(&mut stream, head);
    assert_eq!(stream.read(&mut [0]).unwrap(), 0);
    println!(
        "expanded {} {}",
        2 + 8 * l,
        stream.stream_position().unwrap()
    );
}
fn main() {
    let args = std::env::args().collect::<Vec<_>>();
    let path = Path::new(&args[1]);
    let graph: Digest32 = args[2].parse().unwrap();
    let full: Digest32 = args[3].parse().unwrap();
    let d: usize = args[4].parse().unwrap();
    let l: usize = args[5].parse().unwrap();
    assert!(matches!((d, l), (1024, 24) | (2048, 30) | (2560, 38)));
    assert_eq!(
        Digest32::of_bytes(&std::fs::read("graph.json").unwrap()),
        graph
    );
    let book = std::fs::read("book.f32").unwrap();
    let head = std::fs::read("head.f32").unwrap();
    raw(
        path,
        &std::fs::read_to_string("chunks.txt").unwrap(),
        graph,
        full,
    );
    let roles = head.chunks_exact(4 * (d + 1) * 4).collect::<Vec<_>>();
    let names = ["PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN"];
    let readout = compact(&roles, &names, "roles", graph, full);
    assert!(readout.payloads().concat() == head);
    let pair = compact(&[&book, &head], &["book", "head"], "compact", graph, full);
    expand(path, d, l, pair);
}
