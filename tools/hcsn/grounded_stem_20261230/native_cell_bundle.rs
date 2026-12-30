// Built by native_cell_bundle.py with the pinned, unmodified upstream units.
use std::io::{Read, Cursor};
use CellComponentModeV1::{Cloned, Reinitialized};
use CellParameterBundleAppendDispositionV1::{Appended, IdempotentReplay};
use CellParameterBundleErrorV1 as CellErr;
use PftParameterShardErrorV1 as ShardErr;

const SIZE: usize = 403_296_368;
const CAP: usize = 64 * 1024 * 1024;
const BASE: usize = 135_168;
const HEAD: usize = 403_181_568;
const ROW: usize = 403_263_568;
const BIAS: usize = 403_279_952;
const ZERO: Digest32 = Digest32::ZERO;

fn id(name: &str) -> StableId { StableId::new(name).unwrap() }
fn hash(b: &[u8]) -> Digest32 { Digest32::of_bytes(b) }

fn check_shards(
    data: &mut [u8], job: &PftBoundaryBindingV1, shards: &[PftParameterShardV1],
) -> Digest32 {
    let specs = shards.iter().map(|s| s.spec.clone()).collect::<Vec<_>>();
    let manifest = encode_pft_parameter_shards_v1(job, shards).unwrap();
    let verify = |bytes: &[u8]| {
        let mut cursors = bytes.chunks(CAP).map(Cursor::new).collect::<Vec<_>>();
        let mut readers = cursors.iter_mut().enumerate().map(|(i, reader)| {
            PftParameterShardReaderV1 { owner: i as u32, reader }
        }).collect::<Vec<_>>();
        verify_pft_parameter_shards_v1(job, &specs, &manifest, &mut readers)
    };
    let verified = verify(data).unwrap();
    assert_eq!(verified.shards(), shards);
    assert_eq!(verified.binding(), job);
    assert_eq!(verified.manifest_digest(), hash(&manifest));

    data[0] ^= 1;
    assert_eq!(verify(data).unwrap_err(), ShardErr::PayloadMismatch);
    data[0] ^= 1;
    assert_eq!(verify(&data[..CAP*6]).unwrap_err(), ShardErr::ReaderCoverage);
    let mut wrong = specs.clone();
    wrong[0].layout_digest = wrong[1].layout_digest;
    assert_eq!(decode_pft_parameter_shards_v1(job, &wrong, &manifest), Err(ShardErr::LayoutMismatch));
    let mut stale = job.clone();
    stale.target_generation = job.target_generation.next().unwrap();
    assert_eq!(decode_pft_parameter_shards_v1(&stale, &specs, &manifest), Err(ShardErr::BindingMismatch));
    verified.manifest_digest()
}

// A local extent description. Hepta validates references, so the harness
// must compute these digests from actual bytes and recheck them at readback.
fn artifact(data: &[u8], layout: Digest32, name: &str, lo: usize, hi: usize) -> CasArtifactRefV1 {
    let content = hash(&data[lo..hi]);
    let schema = hash(format!("hcsn.region.v1|{layout}|{name}|{lo}|{hi}").as_bytes());
    CasArtifactRefV1 {
        artifact_id: id(&format!("{name}.{content}")), content_digest: content,
        compatibility_digest: schema, encoded_size_bytes: (hi-lo) as u64,
        manifest_digest: hash(format!("hcsn.reference.v1|{schema}|{content}").as_bytes()),
    }
}

fn bundle(data: &[u8], job: &PftBoundaryBindingV1, parent: Option<&CellParameterBundleV1>)
    -> CellParameterBundleV1
{
    let layout = job.variable_layout_digest;
    let g = job.target_generation;
    let base = artifact(data, layout, "base", BASE, HEAD);
    let entry = |name, start, end, source: Option<Digest32>| {
        let artifact = artifact(data, layout, name, start, end);
        CellComponentRefV1 {
            component_id: id(name), mode: if source.is_some() { Cloned } else { Reinitialized },
            compatibility_digest: artifact.compatibility_digest,
            source_artifact_digest: source, artifact,
        }
    };
    let adapter = entry("input", 0, BASE, parent.map(|p| p.adapter.artifact.content_digest));
    let head = entry("readouts", HEAD, SIZE, None);
    let manifest = CellArtifactManifestV1::from_entries(
        id(&format!("manifest.{}", g.get())),
        vec![base.clone(), adapter.artifact.clone(), head.artifact.clone()],
    ).unwrap();
    let mut b = CellParameterBundleV1 {
        bundle_id: id(&format!("bundle.{}", g.get())),
        identity: CellIdentityV1 {
            cell_id: id("hcsn.cell"), child_id: id(&format!("child.{}", g.get())),
            generation: g, scope_digest: hash(b"hcsn.cell.offline.0.1B"),
            lineage_digest: ZERO,
        },
        parent_predecessor: parent.map(|p| CellBundlePredecessorV1 {
            bundle_id: p.bundle_id.clone(), bundle_digest: p.bundle_digest,
            generation: p.identity.generation, lineage_digest: p.identity.lineage_digest,
        }),
        shared_base: base, adapter, head, artifact_manifest: manifest,
        state_schema_digest: hash(format!("hcsn.offline.v1|{layout}|{}",job.graph_digest).as_bytes()),
        optimizer_lineage_digest: hash(b"hcsn.direct.edit.v1|optimizer=none"),
        rollback_target: None, bundle_digest: ZERO,
    };
    b.seal().unwrap();
    b.validate().unwrap();
    b
}

fn main() {
    let mut input = std::io::stdin().lock();
    let mut read_digest = || {
        let mut bytes = [0u8;32];
        input.read_exact(&mut bytes).unwrap();
        Digest32::from_array(bytes)
    };
    let parent_hash = read_digest();
    let child_hash = read_digest();
    // Only the fields inspected by the shard protocol are bound. No solver,
    // learning request, admitted dataset or publication evidence is asserted.
    let mut job = PftBoundaryBindingV1 {
        operation_id: id("local.shard.check"), base_checkpoint_digest: parent_hash,
        graph_digest: read_digest(), variable_layout_digest: read_digest(),
        target_generation: Generation::new(1).unwrap(), logical_owners: 7,
        trainable_parameters: (SIZE / 4) as u64, outer_step_budget: 0,
        request_digest: ZERO, training_code_digest: ZERO, runtime_tuple_digest: ZERO,
        variable_metric_digest: ZERO, residual_metric_digest: ZERO,
        batch_measure_digest: ZERO, dataset_digest: ZERO, boundary_digest: ZERO,
    };
    let mut shards = Vec::new();
    let mut edits = Vec::new();
    for i in 0..7 {
        let spec = PftParameterShardSpecV1 {
            owner: i as u32, parameters: ((SIZE-i*CAP).min(CAP)/4) as u64,
            encoding: PftParameterEncodingV1::Float32LittleEndian, layout_digest: read_digest(),
        };
        shards.push(PftParameterShardV1 { spec: spec.clone(), bytes_digest: read_digest() });
        edits.push(PftParameterShardV1 { spec, bytes_digest: read_digest() });
    }
    let mut data = vec![0u8; SIZE];
    let mut edit = [0u8; 4100];
    input.read_exact(&mut data).unwrap();
    input.read_exact(&mut edit).unwrap();
    assert_eq!(input.read(&mut [0u8;1]).unwrap(), 0);
    assert_eq!(hash(&data), parent_hash);
    let before = check_shards(&mut data, &job, &shards);
    let parent = bundle(&data, &job, None);
    let mut owner = CellParameterBundleOwnerV1::new(parent.identity.scope_digest).unwrap();
    let r1 = owner.append(ZERO, parent.clone()).unwrap();
    let original_head = data[HEAD..].to_vec();
    data[ROW..ROW+4096].copy_from_slice(&edit[..4096]);
    data[BIAS..BIAS+4].copy_from_slice(&edit[4096..]);
    assert_eq!(hash(&data), child_hash);
    job.target_generation = job.target_generation.next().unwrap();
    let after = check_shards(&mut data, &job, &edits);
    let child = bundle(&data, &job, Some(&parent));
    assert_eq!(parent.shared_base, child.shared_base);
    assert_eq!(parent.adapter.artifact, child.adapter.artifact);
    assert_ne!(parent.head.artifact.content_digest, child.head.artifact.content_digest);

    let mut bad = child.clone();
    bad.bundle_digest = ZERO;
    assert_eq!(bad.validate(), Err(CellErr::DigestMismatch("bundle")));
    let mut bad = child.clone();
    bad.artifact_manifest = parent.artifact_manifest.clone();
    assert!(matches!(bad.seal(), Err(CellErr::InvalidManifest(_))));
    // Locally consistent, but a false inheritance claim against the journal.
    let mut bad = child.clone();
    bad.head.mode = Cloned;
    bad.head.source_artifact_digest = Some(bad.head.artifact.content_digest);
    bad.seal().unwrap();
    bad.validate().unwrap();
    assert!(matches!(owner.append(r1.head_digest, bad), Err(CellErr::MalformedInheritance(_))));
    assert_eq!(owner.append(ZERO, child.clone()), Err(CellErr::CasConflict));
    assert_eq!(owner.head_digest(), r1.head_digest);
    assert_eq!(owner.records().len(), 1);

    let r2 = owner.append(r1.head_digest, child.clone()).unwrap();
    let retry = owner.append(r1.head_digest, child.clone()).unwrap();
    assert_eq!(retry.disposition, IdempotentReplay);
    assert_eq!(owner.replay_receipt(&r2).unwrap(), retry);
    let mut invalid = r2.clone();
    invalid.sequence += 1;
    assert_eq!(owner.replay_receipt(&invalid), Err(CellErr::ReceiptMismatch));
    assert_eq!(owner.records().len(), 2);

    let r3 = owner.rollback_to_old_bundle(r2.head_digest,&parent.bundle_id,id("rollback.3")).unwrap();
    let retry = owner.rollback_to_old_bundle(r2.head_digest,&parent.bundle_id,id("rollback.3")).unwrap();
    assert_eq!(retry.disposition, IdempotentReplay);
    assert_eq!(owner.replay_receipt(&r3).unwrap(), retry);
    let restored = owner.current().unwrap();
    restored.validate().unwrap();
    assert_eq!(restored.identity.generation.get(), 3);
    assert_eq!(restored.artifact_manifest, parent.artifact_manifest);
    assert_eq!(restored.head.mode, Cloned);
    assert_eq!(owner.records().len(), 3);
    for r in [&r1,&r2,&r3] {
        assert_eq!(r.disposition, Appended);
        assert_eq!(r.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(owner.replay_receipt(r).unwrap().disposition, IdempotentReplay);
    }
    // Rehydrate the restored head from the original, immutable head bytes.
    assert_eq!(hash(&original_head), restored.head.artifact.content_digest);
    data[HEAD..].copy_from_slice(&original_head);
    assert_eq!(hash(&data), parent_hash);
    println!("parent_pft_manifest={before}");
    println!("child_pft_manifest={after}");
    println!("shared_base={}", parent.shared_base.content_digest);
    println!("input_adapter={}", parent.adapter.artifact.content_digest);
    println!("original_heads={}", parent.head.artifact.content_digest);
    println!("edited_heads={}", child.head.artifact.content_digest);
    println!("parent_bundle={}", r1.bundle_digest);
    println!("child_bundle={}", r2.bundle_digest);
    println!("restored_bundle={}", r3.bundle_digest);
    println!("restored_bytes={}", hash(&data));
    println!("final_journal={}", owner.head_digest());
}
