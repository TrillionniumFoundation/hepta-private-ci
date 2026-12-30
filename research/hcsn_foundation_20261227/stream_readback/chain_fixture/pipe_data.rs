// Read one already-prepared checkpoint in place. Receipt contains counts only.
// Synthetic administrative context and synthetic environment. No activation.
use serde_json::Value;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;
use std::time::Instant;
use trnm_data_availability::cell::*;

// Child output is compared locally and never echoed. Child stderr is discarded.
// The child receives model data only via stdin. No model path or inherited environment.
use std::io::Read;
use std::io::Write;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;

struct ReaderProcess(Child);

impl Drop for ReaderProcess {
    fn drop(&mut self) {
        if !matches!(self.0.try_wait(), Ok(Some(_))) {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }
}

impl ReaderProcess {
    fn start(exe: &Path, idx: &Path, row: &Value) -> Self {
        assert!(fs::symlink_metadata(exe).unwrap().is_file());
        let info = fs::symlink_metadata(idx).unwrap();
        assert!(info.is_file() && info.len() == row["index_bytes"].as_u64().unwrap());
        let h = Sha256::digest(fs::read(idx).unwrap());
        assert!(hex::encode(h) == row["index"].as_str().unwrap());
        Self(
            Command::new(exe)
                .env_clear()
                .arg(idx)
                .arg(row["manifest"].as_str().unwrap())
                .arg(row["index"].as_str().unwrap())
                .arg(row["payload"].as_u64().unwrap().to_string())
                .stdin(Stdio::piped())
                .stdout(Stdio::piped())
                .stderr(Stdio::null())
                .spawn()
                .unwrap(),
        )
    }

    fn confirm(&mut self, row: &Value) -> Vec<u64> {
        // stdin was taken by the caller and has now been closed. Read one bounded record.
        let mut stdout = Vec::new();
        self.0
            .stdout
            .take()
            .unwrap()
            .take(513)
            .read_to_end(&mut stdout)
            .unwrap();
        assert!(stdout.len() <= 512);
        assert!(self.0.wait().unwrap().success());
        let text = std::str::from_utf8(&stdout)
            .unwrap()
            .strip_suffix('\n')
            .unwrap();
        let items: Vec<_> = text.split(' ').collect();
        assert!(items.len() == 11);
        for (i, key) in ["manifest", "index", "flat_f32le"].iter().enumerate() {
            assert!(items[i] == row[*key].as_str().unwrap());
        }
        let observed: Vec<_> = items[3..]
            .iter()
            .map(|n| n.parse::<u64>().unwrap())
            .collect();
        let wanted: Vec<u64> = serde_json::from_value(row["observed"].clone()).unwrap();
        assert!(observed == wanted);
        observed
    }
}

fn context(runtime: [u8; 32], layout: [u8; 32]) -> CellContextV1 {
    CellContextV1 {
        family: "local-data".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout,
        runtime,
    }
}

fn pack(
    store: &CellStoreV1,
    root: &Path,
    sizes: &[u64],
    ctx: CellContextV1,
    width: u32,
    model: bool,
    roster: &mut Vec<CellManifestV1>,
) -> CellReleaseClosureV1 {
    let mut entries = Vec::new();
    for (i, &size) in sizes.iter().enumerate() {
        let path = if !model {
            "runtime.bin".to_owned()
        } else if i == 0 {
            "manifest.json".to_owned()
        } else {
            format!("pack_{:08}.bin", i - 1)
        };
        let input = root.join(&path);
        let metadata = fs::symlink_metadata(&input).unwrap();
        assert!(metadata.is_file() && metadata.len() == size);
        let m = store.pack_file(&input, ctx.clone(), width).unwrap();
        assert!(m.size() == size && CellManifestV1::decode(&m.encode()).unwrap() == m);
        entries.push(CellClosureFileV1 {
            path,
            role: if !model {
                CellFileRoleV1::Configuration
            } else if i == 0 {
                CellFileRoleV1::Base
            } else {
                CellFileRoleV1::Adapter
            },
            manifest: m.id(),
            payload_sha256: m.payload_sha256(),
            payload_bytes: size,
            dependencies: if i == 0 {
                (1..sizes.len() as u16).collect()
            } else {
                vec![]
            },
        });
        roster.push(m);
    }
    CellReleaseClosureV1::new(
        ctx,
        if model { 2 } else { 1 },
        if model { [7; 32] } else { [6; 32] },
        vec![0],
        entries,
    )
    .unwrap()
}

fn loader(c: &CellReleaseClosureV1, model: bool, sizes: &[u64], width: u32) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: c.id(),
        context: c.release().context().clone(),
        selected_generation: if model { 2 } else { 1 },
        loader_profile: if model { [7; 32] } else { [6; 32] },
        required_roles: if model {
            vec![CellFileRoleV1::Base, CellFileRoleV1::Adapter]
        } else {
            vec![CellFileRoleV1::Configuration]
        },
        max_payload_bytes: sizes.iter().sum(),
        max_chunks: sizes.iter().map(|x| x.div_ceil(width as u64)).sum(),
    }
}

fn run(source: &Path, scratch: &Path, exe: &Path, index: &Path, row: &Value) -> Value {
    let width = row["width"].as_u64().unwrap() as u32;
    let sizes: Vec<u64> = serde_json::from_value(row["model_bytes"].clone()).unwrap();
    let frames: Vec<Vec<usize>> = serde_json::from_value(row["frames"].clone()).unwrap();
    let plan_id: [u8; 32] = hex::decode(row["plan_sha256"].as_str().unwrap())
        .unwrap()
        .try_into()
        .unwrap();
    let plan_text: String = frames
        .iter()
        .map(|line| {
            line.iter()
                .map(|s| s.to_string())
                .collect::<Vec<_>>()
                .join(" ")
                + "\n"
        })
        .collect();
    assert!(<[u8; 32]>::from(Sha256::digest(plan_text.as_bytes())) == plan_id);
    let environment_bytes = b"synthetic-runtime-v1";
    let env_sizes = [environment_bytes.len() as u64];
    assert!(env_sizes == [20] && sizes.len() == frames.len() + 1);
    let total: u64 = sizes.iter().sum::<u64>() + env_sizes[0];
    let chunks: u64 = sizes.iter().map(|n| n.div_ceil(width as u64)).sum::<u64>() + 1;
    assert!(total == row["observed_bytes"].as_u64().unwrap() + 20);
    assert!(chunks == row["model_pieces"].as_u64().unwrap() + 1);
    let db = scratch.join("local.sqlite");
    let config = CellCacheConfigV4 {
        max_database_bytes: 8u64 << 30,
        max_logical_bytes: 5u64 << 30,
        max_chunk_rows: 8192,
        max_manifest_rows: 512,
    };
    let store = CellStoreV1::open(&db, config).unwrap();
    fs::write(scratch.join("runtime.bin"), environment_bytes).unwrap();
    let mut roster = Vec::new();
    let env = pack(
        &store,
        scratch,
        &env_sizes,
        context([5; 32], [4; 32]),
        width,
        false,
        &mut roster,
    );
    let model = pack(
        &store,
        source,
        &sizes,
        context(env.id(), plan_id),
        width,
        true,
        &mut roster,
    );
    assert!(hex::encode(roster[1].payload_sha256()) == row["manifest"].as_str().unwrap());
    let ordered_ids: Vec<_> = roster.iter().skip(2).map(|m| m.id()).collect();
    assert!(ordered_ids.len() == frames.len());
    let m = loader(&model, true, &sizes, width);
    let e = loader(&env, false, &env_sizes, width);
    roster.sort_by_key(|x| x.id());
    let root = CellModelReleaseRootV1::new(model, vec![]).unwrap();
    let version = CellVersionManifestV1::new(root, env, roster).unwrap();
    let wire = version.encode();
    let parsed = CellVersionManifestV1::decode(&wire).unwrap();
    assert!(parsed.encode() == wire);
    let owner = CellVersionLoaderContextV1 {
        commitment: version.commitment(),
        model: &m,
        environment: &e,
    };
    parsed.verify_for_loader(&owner).unwrap();
    let deadline = Instant::now() + Duration::from_secs(1200);
    let session = || {
        CellContentReadSessionV2::new(
            CellReleaseLimitsV1 {
                deadline,
                max_payload_bytes: total,
                max_chunks: chunks,
            },
            1,
        )
        .unwrap()
    };
    let expected_usage = CellContentReadUsageV2 {
        attempted_scans: 1,
        reserved_payload_bytes: total,
        reserved_chunks: chunks,
    };
    let mut first = session();
    let captured =
        CellVersionContentV2::capture_cached(&parsed, &store, &owner, &mut first).unwrap();
    assert!(first.usage() == expected_usage);
    let pin = captured.commitment();
    let raw = captured.encode();
    let content = CellVersionContentV2::decode(&raw).unwrap();
    assert!(content.encode() == raw && content.version() == &parsed);
    drop(store);
    let store = CellStoreV1::open_read_only(&db).unwrap();
    let checked = content
        .verify_cached(&store, &owner, pin, &mut session())
        .unwrap();
    assert!(checked.content() == &captured && checked.usage() == expected_usage);
    let bound = content.pin_for_owner(&owner, pin).unwrap();
    let manifests = parsed.manifests();
    assert!(manifests.len() == sizes.len() + 1);
    let mappings: Vec<_> = manifests
        .iter()
        .map(|member| {
            bound.verify_manifest(member).unwrap();
            let limits = CellReleaseLimitsV1 {
                deadline,
                max_payload_bytes: member.size(),
                max_chunks: member.chunks().len() as u64,
            };
            let bind = CellBep52StorageBindingV2::from_pinned_store(
                member,
                member.id(),
                member.context(),
                &store,
                limits,
            )
            .unwrap();
            let check = CellBep52StorageBindingV2::from_pinned_mapping(
                member,
                member.id(),
                member.context(),
                bind.mapping_id(),
                &bind.mapping_bytes(),
            )
            .unwrap();
            assert!(check == bind);
            check
        })
        .collect();
    let cbm2 = mappings
        .iter()
        .map(|b| b.mapping_bytes().len())
        .sum::<usize>();
    let tcm1 = manifests.iter().map(|t| t.encode().len()).sum::<usize>();
    let leaves = manifests
        .iter()
        .map(|t| t.size().div_ceil(16_384))
        .sum::<u64>();
    let usage = store.cache_usage().unwrap();
    let plan = CellBep52ReleasePlanV2::new(parsed.clone(), &owner, mappings).unwrap();
    assert!(plan.chunks() == chunks && plan.payload_bytes() == total);
    // Independent payload check against the previously verified flattened checkpoint.
    // Keep a single logical pack in memory, and drop its 128-byte frame headers only here.
    // No pipe opens until full TCV2 readback and all CBM2 mappings have been checked.
    let mut child = ReaderProcess::start(exe, index, row);
    let mut input = child.0.stdin.take().unwrap();
    let mut sent = 0u64;
    let mut flat = Sha256::new();
    let mut scalar_bytes = 0usize;
    for (&id, line) in ordered_ids.iter().zip(&frames) {
        let member = store.manifest(id).unwrap().unwrap();
        bound.verify_manifest(&member).unwrap();
        assert!(member.size() <= 64 << 20);
        let mut pack_bytes = Vec::with_capacity(member.size() as usize);
        for (i, part) in member.chunks().iter().enumerate() {
            let payload = store.chunk(part.sha256).unwrap().unwrap();
            bound.verify_chunk(id, i, &payload).unwrap();
            pack_bytes.extend_from_slice(&payload);
        }
        let mut offset = 0usize;
        for &len in line {
            assert!(len >= 132 && len % 4 == 0);
            flat.update(&pack_bytes[offset + 128..offset + len]);
            offset += len;
            scalar_bytes += len - 128;
        }
        assert!(offset == pack_bytes.len());
        // Preserve the original NPY headers. Exclude manifest.json and the example environment.
        input.write_all(&pack_bytes).unwrap();
        sent += pack_bytes.len() as u64;
    }
    drop(input);
    let observed = child.confirm(row);
    assert!(observed[3] == sent && sent == row["payload"].as_u64().unwrap());
    assert!(hex::encode(flat.finalize()) == row["flat_f32le"].as_str().unwrap());
    json!({
        "scale":row["scale"], "width":width, "model_files":sizes.len(),
        "model_bytes":total-20, "chunks_with_env":chunks, "payload_with_env":total,
        "members_with_env":sizes.len()+1, "synthetic_environment_bytes":20,
        "frames":frames.iter().map(|l| l.len()).sum::<usize>(), "flat_f32_bytes":scalar_bytes,
        "leaf_count_with_env":leaves, "cache_chunk_rows":usage.chunk_rows,
        "cache_manifest_rows":usage.manifest_rows,
        "tcm1_bytes":tcm1, "tcv1_bytes":wire.len(), "tcv2_bytes":raw.len(), "cbm2_bytes":cbm2,
        "source_manifest_matched":true,"layout_matched":true, "flat_f32_matched":true,
        "tcv2_verified_after_read_only_reopen":true, "cbm2_derived_from_cache":true,
        "native_release_plan_accepted":true, "independent_owner_authorization":false,
        "network_availability_measured":false,
        "pipe_bytes":sent, "pipe_fields_matched":11, "receiver_exited_successfully":true,
        "receiver_index_verified":true, "recipient_flat_sha256_matched":true,
        "tensors":observed[0], "recipient_frames":observed[1], "owners":observed[2],
        "parameters":observed[4], "buffers":observed[5],
        "nonzero_parameters":observed[6], "nonzero_buffers":observed[7]
    })
}

fn main() {
    // Suppress data-bearing panic payloads. Only source locations leave the process.
    std::panic::set_hook(Box::new(|info| {
        if let Some(loc) = info.location() {
            eprintln!("check_failed_line_{}", loc.line());
        }
    }));
    let mut args = std::env::args_os().skip(1);
    let source = PathBuf::from(args.next().unwrap());
    let scratch = PathBuf::from(args.next().unwrap());
    let scale = args.next().unwrap().into_string().unwrap();
    let exe = PathBuf::from(args.next().unwrap());
    let index = PathBuf::from(args.next().unwrap());
    let data: Value = serde_json::from_str(include_str!("inputs.json")).unwrap();
    println!("{}", run(&source, &scratch, &exe, &index, &data[&scale]));
}
