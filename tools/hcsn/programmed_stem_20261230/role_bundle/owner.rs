// Adapted from grounded_stem_20261230/native_cell_bundle.rs at e87790d1cdb0447dafdbbd01399f42586febe470.
use std::io::Write;
use std::io::{Read, Cursor};
use CellComponentModeV1::{Cloned, Reinitialized};
use CellParameterBundleAppendDispositionV1::{Appended, IdempotentReplay};
use CellParameterBundleErrorV1 as CellErr;
use PftParameterShardErrorV1 as ShardErr;

const BASE: usize = 623 * 4;
const HEAD: usize = BASE + (3 * 129 + 8) * 4;
const SIZE: usize = HEAD + 912 * 5 * 4;
const OFF: [usize;4] = [0,BASE,HEAD,SIZE];
const ZERO: Digest32 = Digest32::ZERO;

fn id(name: &str) -> StableId { StableId::new(name).unwrap() }
fn hash(b: &[u8]) -> Digest32 { Digest32::of_bytes(b) }

fn check_shards(
    data: &mut [u8], job: &PftBoundaryBindingV1, shards: &[PftParameterShardV1],
) -> Digest32 {
    let specs = shards.iter().map(|s| s.spec.clone()).collect::<Vec<_>>();
    let manifest = encode_pft_parameter_shards_v1(job, shards).unwrap();
    let verify = |bytes: &[u8]| {
        let mut cursors = OFF.windows(2).filter(|p| p[1] <= bytes.len()).map(|p| Cursor::new(&bytes[p[0]..p[1]])).collect::<Vec<_>>();
        let mut readers = cursors.iter_mut().enumerate().map(|(i, reader)| {
            PftParameterShardReaderV1 { owner: i as u32, reader }
        }).collect::<Vec<_>>();
        verify_pft_parameter_shards_v1(job, &specs, &manifest, &mut readers)
    };
    let verified = verify(data).unwrap();
    assert_eq!(verified.shards(), shards);
    assert_eq!(verified.binding(), job);
    assert_eq!(verified.manifest_digest(), hash(&manifest));

    for i in [0,BASE,HEAD] {
        data[i] ^= 1;
        assert_eq!(verify(data).unwrap_err(), ShardErr::PayloadMismatch);
        data[i] ^= 1;
    }
    assert_eq!(verify(&data[..HEAD]).unwrap_err(), ShardErr::ReaderCoverage);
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
            generation: g, scope_digest: hash(b"hcsn.cell.offline.roles.v1"),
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

type Cas = Vec<(Digest32,Vec<u8>)>;

fn take(input: &mut impl Read) -> Digest32 {
    let mut bytes = [0u8;32];
    input.read_exact(&mut bytes).unwrap();
    Digest32::from_array(bytes)
}

fn remember(cas: &mut Cas, bytes: &[u8]) {
    for w in OFF.windows(2) {
        let part=&bytes[w[0]..w[1]];
        let key=hash(part);
        if let Some(old)=cas.iter().find(|p|p.0==key) {
            assert_eq!(part,old.1.as_slice());
        } else {
            cas.push((key,part.to_vec()));
        }
    }
}

fn readback(cas: &Cas, b:&CellParameterBundleV1) -> Option<Vec<u8>> {
    b.validate().ok()?;
    let mut out=Vec::new();
    for (i,r) in [&b.adapter.artifact,&b.shared_base,&b.head.artifact].into_iter().enumerate() {
        let (_,v)=cas.iter().find(|x|x.0==r.content_digest)?;
        if v.len()!=OFF[i+1]-OFF[i] || hash(v)!=r.content_digest ||
           r.encoded_size_bytes!=v.len() as u64 {return None;}
        out.extend_from_slice(v);
    }
    Some(out)
}

fn main(){
    let mut input=std::io::stdin().lock();
    let mut output=std::io::stdout().lock();
    let mut job=PftBoundaryBindingV1 {
        operation_id:id("role.local.check"), base_checkpoint_digest:take(&mut input),
        graph_digest:take(&mut input), variable_layout_digest:take(&mut input),
        target_generation:Generation::new(1).unwrap(),logical_owners:3,
        trainable_parameters:(SIZE/4) as u64,outer_step_budget:0,
        request_digest: ZERO, training_code_digest: ZERO, runtime_tuple_digest: ZERO,
        variable_metric_digest: ZERO, residual_metric_digest: ZERO,
        batch_measure_digest: ZERO, dataset_digest: ZERO, boundary_digest: ZERO,
    };
    let specs=(0..3).map(|i| PftParameterShardSpecV1{
        owner:i as u32, parameters:((OFF[i+1]-OFF[i])/4) as u64,
        encoding:PftParameterEncodingV1::Float32LittleEndian, layout_digest:take(&mut input)
    }).collect::<Vec<_>>();
    let mut ledger=CellParameterBundleOwnerV1::new(hash(b"hcsn.cell.offline.roles.v1")).unwrap();
    let mut cas=Cas::new();
    let mut history=Vec::<CellParameterBundleV1>::new();
    let mut receipts=Vec::new();
    for (n,g) in [0usize,1,2,3,2,1,0].into_iter().enumerate() {
        job.target_generation=Generation::new((n+1) as u64).unwrap();
        let predecessor=ledger.head_digest();
        let (r,replay,pft)=if n<4 {
            let shards=specs.iter().map(|s|PftParameterShardV1{
                spec:s.clone(),bytes_digest:take(&mut input)
            }).collect::<Vec<_>>();
            let mut bytes=vec![0;SIZE];
            input.read_exact(&mut bytes).unwrap();
            if n==0 {assert_eq!(hash(&bytes),job.base_checkpoint_digest);}
            let manifest=check_shards(&mut bytes,&job,&shards);
            let next=bundle(&bytes,&job,history.last());
            if let Some(parent)=history.last() {
                assert_eq!(parent.shared_base,next.shared_base);
                assert_eq!(parent.adapter.artifact,next.adapter.artifact);
                assert_ne!(parent.head.artifact.content_digest,next.head.artifact.content_digest);
                let mut bad=next.clone();
                bad.head.mode=Cloned;
                bad.head.source_artifact_digest=Some(bad.head.artifact.content_digest);
                bad.seal().unwrap();
                bad.validate().unwrap();
                assert!(matches!(ledger.append(predecessor,bad),Err(CellErr::MalformedInheritance(_))));
                assert_eq!(ledger.append(ZERO,next.clone()),Err(CellErr::CasConflict));
                assert_eq!(ledger.head_digest(),predecessor);
                assert_eq!(ledger.records().len(),n);
            }
            remember(&mut cas,&bytes);
            let a=ledger.append(predecessor,next.clone()).unwrap();
            let b=ledger.append(predecessor,next.clone()).unwrap();
            history.push(next);
            (a,b,manifest)
        } else {
            let target=&history[g].bundle_id;
            let name=id(&format!("undo.{}",n+1));
            let a=ledger.rollback_to_old_bundle(predecessor,target,name.clone()).unwrap();
            let b=ledger.rollback_to_old_bundle(predecessor,target,name).unwrap();
            let now=ledger.current().unwrap();
            assert_eq!(now.head.mode,Cloned);
            assert_eq!(now.artifact_manifest,history[g].artifact_manifest);
            let mut raw=readback(&cas,now).unwrap();
            let shards=specs.iter().enumerate().map(|(i,s)|PftParameterShardV1{
                spec:s.clone(),bytes_digest:hash(&raw[OFF[i]..OFF[i+1]])
            }).collect::<Vec<_>>();
            (a,b,check_shards(&mut raw,&job,&shards))
        };
        assert_eq!(replay.disposition,IdempotentReplay);
        assert_eq!(ledger.replay_receipt(&r).unwrap(),replay);
        assert_eq!(r.disposition,Appended);
        assert_eq!(r.authority,AuthorityPosture::DENY_ALL);
        assert_eq!(ledger.records().len(),n+1);
        let mut stale=r.clone();
        stale.sequence+=1;
        assert_eq!(ledger.replay_receipt(&stale),Err(CellErr::ReceiptMismatch));
        let now=ledger.current().unwrap();
        assert_eq!(now.identity.generation,job.target_generation);
        let raw=readback(&cas,now).unwrap();
        assert_eq!(raw,readback(&cas,&history[g]).unwrap());
        let mut corrupt=cas.clone();
        corrupt[0].1[0]^=1;
        assert_eq!(readback(&corrupt,now),None);
        assert_eq!(readback(&cas[1..].to_vec(),now),None);
        for key in [pft,r.bundle_digest,r.head_digest,hash(&raw)] {
            writeln!(output,"{key}").unwrap();
        }
        output.write_all(&raw).unwrap();
        receipts.push(r);
    }
    assert_eq!(input.read(&mut [0u8;1]).unwrap(),0);
    assert_eq!(cas.len(),6);
    for r in receipts {
        assert_eq!(ledger.replay_receipt(&r).unwrap().disposition,IdempotentReplay);
    }
}
