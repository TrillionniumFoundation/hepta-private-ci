//! Offline interoperability check for a pinned, data-only TCV1 example.
//! Supply precomputed owner commitments, a private cache and an empty output directory.
use std::{
    env, fs, path::Path,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    digest_hex, CellCacheConfigV4, CellFileRoleV1, CellLoaderContextV1,
    CellReleaseClosureV1, CellReleaseLimitsV1, CellStoreV1,
    CellVersionLoaderContextV1, CellVersionManifestV1,
};

fn owner(c: &CellReleaseClosureV1, role: CellFileRoleV1) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: c.id(),
        context: c.release().context().clone(),
        selected_generation: c.selected_generation(),
        loader_profile: c.loader_profile(),
        required_roles: vec![role],
        max_payload_bytes: 32 << 20,
        max_chunks: 1024,
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().collect();
    if !(7..=8).contains(&args.len()) {
        return Err("usage: bridge520 pins received.tcv1 chunks db output fill|read [parent.tcv1]".into());
    }
    let pins = fs::read_to_string(&args[1])?;
    let v = CellVersionManifestV1::decode(&fs::read(&args[2])?)?;
    let id: String = v.commitment().iter().map(|b| format!("{b:02x}")).collect();
    let actual = format!("{} {} {}", id, digest_hex(v.model().id()), digest_hex(v.environment().id()));
    if pins.trim() != actual {
        return Err("owner pins differ".into());
    }
    // Membership and context are derived only after equality with the frozen roots.
    let parents = if args.len()==8 {
        let parent = CellVersionManifestV1::decode(&fs::read(&args[7])?)?;
        vec![parent.model().clone()]
    } else {
        Vec::new()
    };
    v.model().verify_parent_roots(&parents)?;
    let model = owner(v.model().closure(), CellFileRoleV1::Base);
    let environment = owner(v.environment(), CellFileRoleV1::Configuration);
    let ctx = CellVersionLoaderContextV1 {
        commitment: v.commitment(), model: &model, environment: &environment,
    };
    v.verify_for_loader(&ctx)?;
    let db = Path::new(&args[4]);
    let mut add_manifests = 0_u64;
    let mut add_chunks = 0_u64;
    let mut add_bytes = 0_u64;
    match args[6].as_str() {
        "fill" => {
            let store = CellStoreV1::open(db, CellCacheConfigV4 {
                max_database_bytes: 64 << 20,
                max_logical_bytes: 32 << 20,
                max_chunk_rows: 1024,
                max_manifest_rows: 512,
            })?;
            for m in v.manifests() {
                if store.manifest(m.id())?.is_none() {
                    store.put_manifest(m.id(), &m.encode())?;
                    add_manifests += 1;
                }
                for chunk in m.chunks() {
                    if store.chunk(chunk.sha256)?.is_none() {
                        let data = fs::read(Path::new(&args[3]).join(digest_hex(chunk.sha256)))?;
                        store.put_chunk(chunk, &data)?;
                        add_chunks += 1;
                        add_bytes += data.len() as u64;
                    }
                }
            }
        }
        "read" => {}
        _ => return Err("mode".into()),
    }
    let store = CellStoreV1::open_read_only(db)?;
    let deadline = Instant::now()+Duration::from_secs(10);
    let report = v.verify_cached(&store, &ctx, CellReleaseLimitsV1 {
        max_payload_bytes: 32 << 20, max_chunks: 1024, deadline,
    })?;
    for m in v.manifests() {
        let stored = store.manifest(m.id())?.ok_or("missing manifest")?;
        let dest = Path::new(&args[5]).join(digest_hex(m.id()));
        store.materialize_until(&stored, &dest, deadline)?;
    }
    let u = store.cache_usage()?;
    println!("{} {} {} {} {} {} {} {} {}",
        report.manifests, report.chunks, report.payload_bytes,
        u.manifest_rows, u.chunk_rows, u.logical_bytes,
        add_manifests, add_chunks, add_bytes);
    Ok(())
}
