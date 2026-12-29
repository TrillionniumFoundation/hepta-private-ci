//! Local file and cache compatibility check for trnm-data-availability.
//! Run in a fresh caller-owned scratch directory. Never accepts source paths.
//! Input descriptions and the local writer-to-reader handoff use private pipes.
//! The only intended published output is the second process's count summary.
use serde::Deserialize;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeSet,
    fs::{self, File},
    io::{self, Read},
    path::Path,
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

type Hash = [u8; 32];
const CACHE: &str = "temporary.sqlite";
const WIDTH: u32 = 4 * 1024 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Tensor {
    name: String,
    shape: Vec<u64>,
    digest: Hash,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Item {
    bytes: u64,
    digest: Hash,
    tensors: Vec<Tensor>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    layout: Hash,
    items: Vec<Item>,
    link: Option<Link>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Link {
    manifests: Vec<Hash>,
    closure: Hash,
    root: Hash,
    contract: Hash,
    model: Hash,
}

fn path(i: usize) -> String {
    format!("pack_{i:02}.safetensors")
}
fn file_hash(i: usize, item: &Item) {
    let p = path(i);
    assert!(fs::symlink_metadata(&p).unwrap().file_type().is_file());
    let mut f = File::open(p).unwrap();
    assert_eq!(f.metadata().unwrap().len(), item.bytes);
    let mut h = Sha256::new();
    assert_eq!(io::copy(&mut f, &mut h).unwrap(), item.bytes);
    let digest: Hash = h.finalize().into();
    assert!(digest == item.digest);
}

fn process(q: Request) -> Value {
    let n = q.items.len();
    assert!((1..=12).contains(&n));
    let writing = q.link.is_none();
    let mut total = 0u64;
    let mut chunks = 0usize;
    let mut names = BTreeSet::new();
    let mut aggregate = Sha256::new();
    for (i, item) in q.items.iter().enumerate() {
        assert!((1..=35_000_000).contains(&item.bytes));
        assert!((1..=208).contains(&item.tensors.len()));
        assert!(item.tensors.windows(2).all(|p| p[0].name < p[1].name));
        for t in &item.tensors {
            assert!(names.insert(&t.name));
        }
        file_hash(i, item);
        aggregate.update(item.digest);
        total += item.bytes;
        chunks += item.bytes.div_ceil(u64::from(WIDTH)) as usize;
    }
    // Only format identifiers for this local experiment, not deployment settings.
    let context = CellContextV1 {
        family: "local-format-roundtrip".into(),
        base: aggregate.finalize().into(),
        parent: [1; 32],
        tokenizer: [2; 32],
        layout: q.layout,
        runtime: [4; 32],
    };
    let cache = Path::new(CACHE);
    let store = if writing {
        assert!(!cache.try_exists().unwrap());
        CellStoreV1::open(
            cache,
            CellCacheConfigV4 {
                max_database_bytes: 768 * 1024 * 1024,
                max_logical_bytes: 512 * 1024 * 1024,
                max_chunk_rows: chunks as u64,
                max_manifest_rows: n as u64,
            },
        )
        .unwrap()
    } else {
        assert_eq!(q.link.as_ref().unwrap().manifests.len(), n);
        CellStoreV1::open_read_only(cache).unwrap()
    };
    let mut files = Vec::new();
    let mut schema = Vec::new();
    let mut ids = Vec::new();
    for (i, item) in q.items.iter().enumerate() {
        let name = path(i);
        let m = match &q.link {
            None => store
                .pack_file(Path::new(&name), context.clone(), WIDTH)
                .unwrap(),
            Some(link) => store.manifest(link.manifests[i]).unwrap().unwrap(),
        };
        assert_eq!(m.context(), &context);
        assert_eq!(m.payload_sha256(), item.digest);
        assert_eq!(m.size(), item.bytes);
        assert_eq!(m.chunk_bytes(), WIDTH);
        assert_eq!(
            m.chunks().len() as u64,
            item.bytes.div_ceil(u64::from(WIDTH))
        );
        if let Some(link) = &q.link {
            assert!(link.manifests[i] == m.id());
        }
        ids.push(m.id());
        files.push(CellClosureFileV1 {
            path: name,
            role: CellFileRoleV1::Base,
            manifest: m.id(),
            payload_sha256: item.digest,
            payload_bytes: item.bytes,
            dependencies: vec![],
        });
        schema.push(CellTensorFileV1 {
            file_index: i as u16,
            tensors: item
                .tensors
                .iter()
                .map(|t| CellTensorSpecV1 {
                    name: t.name.clone(),
                    shape: t.shape.clone(),
                    dtype: CellTensorDTypeV1::F32,
                })
                .collect(),
        });
    }
    let closure =
        CellReleaseClosureV1::new(context.clone(), 1, [5; 32], (0..n as u16).collect(), files)
            .unwrap();
    let expected = CellLoaderContextV1 {
        closure_id: closure.id(),
        context,
        selected_generation: 1,
        loader_profile: closure.loader_profile(),
        required_roles: vec![CellFileRoleV1::Base],
        max_payload_bytes: total,
        max_chunks: chunks as u64,
    };
    let root = CellModelReleaseRootV1::new(closure, vec![]).unwrap();
    let contract = CellTensorContractV1::new(root.id(), schema).unwrap();
    let wire = contract.encode();
    assert!(wire.starts_with(b"TMT1"));
    let restored = CellTensorContractV1::decode(&wire).unwrap();
    assert!(contract == restored);
    let model = CellTensorModelManifestV1::new(root, restored).unwrap();
    let model_bytes = model.encode();
    assert!(model_bytes.starts_with(b"TMA1"));
    let decoded = CellTensorModelManifestV1::decode(&model_bytes).unwrap();
    assert!(decoded == model);
    let Some(link) = q.link else {
        // The caller stores this only in memory. No tensor names, shapes or bytes.
        return json!({"manifests":ids,"closure":expected.closure_id,
            "root":model.root().id(),"contract":model.contract().id(),"model":model.id()});
    };
    assert!(
        link.manifests == ids
            && link.closure == expected.closure_id
            && link.root == decoded.root().id()
            && link.contract == decoded.contract().id()
            && link.model == decoded.id()
    );
    let deadline = Instant::now() + Duration::from_secs(10);
    let mut direct = Vec::new();
    for (i, item) in q.items.iter().enumerate() {
        let r = decoded
            .contract()
            .verify_reader(
                decoded.root(),
                link.contract,
                i as u16,
                &mut File::open(path(i)).unwrap(),
                deadline,
            )
            .unwrap();
        assert!(r.contract_id == link.contract && r.model_root == link.root);
        assert_eq!(r.file_index, i as u16);
        assert_eq!(r.tensor_count, item.tensors.len());
        assert_eq!(r.payload_bytes, item.bytes);
        assert!(r.payload_sha256 == item.digest);
        direct.push(r);
    }
    let stop = AtomicBool::new(false);
    let mut pool = CellResidencyV1::new(CellResidencyConfigV1 {
        max_resident_bytes: total,
        max_resident_closures: 1,
        max_chunk_references: chunks,
    })
    .unwrap();
    pool.prepare_cached(&store, decoded.root().closure(), &expected, deadline, &stop)
        .unwrap();
    let usage = pool.usage();
    assert_eq!(usage.resident_closures, 1);
    assert_eq!(usage.chunk_references, chunks);
    drop(store);
    let resident = pool
        .admit_local_tensor_model(&decoded, link.model, &expected, deadline, &stop)
        .unwrap();
    assert!(Instant::now() <= deadline);
    assert!(
        resident.manifest_id() == link.model
            && resident.closure_id() == link.closure
            && resident.contract_id() == link.contract
            && resident.model_root() == link.root
    );
    assert_eq!(resident.files().len(), n);
    let mut copied = 0u64;
    let mut checked = 0;
    let mut segmented = 0;
    let mut samples = 0;
    let mut scratch = vec![0u8; 65536];
    for (i, item) in q.items.iter().enumerate() {
        let file = &resident.files()[i];
        assert_eq!(file.file_index(), i as u16);
        assert_eq!(file.path(), path(i));
        assert_eq!(file.readback(), &direct[i]);
        assert_eq!(file.tensors().len(), item.tensors.len());
        for t in &item.tensors {
            let view = resident.tensor(i as u16, &t.name).unwrap();
            assert!(
                view.name() == t.name
                    && view.shape() == t.shape
                    && view.dtype() == CellTensorDTypeV1::F32
            );
            let size = t
                .shape
                .iter()
                .try_fold(4u64, |n, &d| n.checked_mul(d))
                .unwrap();
            assert_eq!(view.byte_length(), size);
            let mut pos = 0u64;
            let mut h = Sha256::new();
            let mut probes = BTreeSet::from([0, size / 4 - 1]);
            let mut span = 0u64;
            for segment in view.segments() {
                span += segment.len() as u64;
                if span < size {
                    probes.insert((span - 1) / 4);
                    probes.insert(span / 4);
                }
            }
            assert_eq!(span, size);
            segmented += usize::from(view.segments().len() > 1);
            while pos < size {
                let len = (size - pos).min(scratch.len() as u64) as usize;
                view.copy_bytes(pos, &mut scratch[..len]).unwrap();
                for &p in probes.range(pos / 4..(pos + len as u64) / 4) {
                    let start = (4 * p - pos) as usize;
                    let read = view.read_f32(p).unwrap();
                    assert!(read.to_le_bytes() == scratch[start..start + 4]);
                    samples += 1;
                }
                h.update(&scratch[..len]);
                pos += len as u64;
            }
            let digest: Hash = h.finalize().into();
            assert!(digest == t.digest);
            copied += pos;
            checked += 1;
        }
    }
    assert_eq!(names.len(), checked);
    assert!(pool.selection().is_none() && pool.usage() == usage);
    json!({"files":n,"direct":direct.len(),"resident_files":resident.files().len(),
        "names":names.len(),"axes":checked,"dtype_f32":checked,"digest_matches":checked,
        "copied_bytes":copied,"f32_elements":copied/4,"container_bytes":total,
        "segmented_tensors":segmented,"f32_scalar_checks":samples,"chunk_references":chunks,
        "resident_closures":usage.resident_closures,"unique_chunks":usage.unique_chunks,
        "resident_bytes":usage.unique_payload_bytes,"contract_bytes":wire.len(),
        "model_manifest_bytes":model_bytes.len()})
}

fn main() {
    // Keep diagnostics free of names, paths and value bytes. No data over a terminal.
    use std::io::IsTerminal;
    std::panic::set_hook(Box::new(|info| {
        eprintln!(
            "validation stopped at source line {}",
            info.location().map_or(0, |p| p.line())
        );
    }));
    assert!(!io::stdin().is_terminal() && !io::stdout().is_terminal());
    let mut body = Vec::new();
    io::stdin()
        .take(1024 * 1024 + 1)
        .read_to_end(&mut body)
        .unwrap();
    assert!(body.len() <= 1024 * 1024);
    println!("{}", process(serde_json::from_slice(&body).unwrap()));
}
