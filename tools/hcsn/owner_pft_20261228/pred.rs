// Appended to the pinned field_binding test adapter, with generation 2.
// The original five Rust source modules are never edited.
fn numeric(root: &Path, folder: &Path, size: &str, d: usize, s: usize,
           case: &Value, native: &Value, shape: &Value) -> Digest32 {
    assert_eq!(shape["size"].as_str().unwrap(), size);
    assert_eq!(shape["base"], native["base"]);
    assert_eq!(case["binding"]["base"], native["base"]);
    let n = shape["elements"].as_u64().unwrap() as usize;
    assert_eq!(shape["protected_bytes"].as_u64().unwrap() as usize, 4*(n-d-1));
    let mut child = read(folder, "p0.f32");
    child.extend_from_slice(&read(folder, "p1.f32"));
    assert_eq!(child.len(), 4*(d+1));
    let patch = Digest32::of_bytes(&child);
    assert_eq!(patch, pin(&native["rows"][s]["patch"]));
    let raw = read(root, &format!("{size}.prior"));
    assert_eq!(Digest32::of_bytes(&raw), pin(&shape["prior"]));
    assert_eq!(raw.len(), child.len());
    let unpack = |x: &[u8]| f32::from_le_bytes(x.try_into().unwrap());
    let mut quantized = Vec::new();
    for (k, (a,b)) in raw.chunks_exact(4).zip(child.chunks_exact(4)).enumerate() {
        let x = f64::from(unpack(a));
        let z = f64::from(unpack(b));
        let t = if k == d { (1+s) as f64 / 6.0 } else { 0.0 };
        assert!(x.is_finite() && z.is_finite());
        assert_eq!(unpack(b).to_bits(), (((x+t)/2.0) as f32).to_bits());
        assert!((2.0*z-x-t).abs() <= 1.0/16_777_216.0);
        assert!((z-x+0.5*(x-t)).abs() <= 1.0/33_554_432.0);
        quantized.push((z*16_777_216.0).round_ties_even() as i64);
    }
    let values: Value = serde_json::from_slice(&read(folder, "forward.json")).unwrap();
    let unit = 16_777_216_i64;
    for j in 0..9_i64 {
        let mut total = quantized[d]*unit;
        for (k,w) in quantized[..d].iter().enumerate() {
            let h = if j==0 { 0 } else { (k as i64*(7919+j)+j*65537)%(2*unit)-unit };
            total = total.checked_add(w.checked_mul(h).unwrap()).unwrap();
        }
        assert_eq!(values["values"][j as usize].as_i64().unwrap(), total/unit);
    }
    let offsets = [4*(n-20*d-20), 4*(n-16*d-20)];
    let labels = ["heads.PRED.weight", "heads.PRED.bias"];
    let layout: Value = serde_json::from_slice(&read(folder, "control-layout.json")).unwrap();
    for i in 0..2_usize {
        let p = &case["parts"][i];
        assert_eq!(p["elements"].as_u64().unwrap() as usize, [d, 1][i]);
        assert_eq!(p["tensor"].as_str().unwrap(), labels[i]);
        assert_eq!(p["row"].as_u64().unwrap(), 0);
        assert_eq!(p["offset"].as_u64().unwrap() as usize, offsets[i]);
        for key in ["elements", "tensor", "row", "offset", "encoding", "index"] {
            assert_eq!(p[key], layout[i][key]);
        }
        let mut entry = serde_json::to_vec(&layout[i]).unwrap();
        entry.push(b'\n');
        assert_eq!(Digest32::of_bytes(&entry), pin(&p["layout_sha256"]));
    }
    patch
}

fn main() {
    let arg = std::env::args_os().nth(1).unwrap();
    let root = Path::new(&arg);
    let native: Value = serde_json::from_slice(&read(root, "native.json")).unwrap();
    let physical: Value = serde_json::from_slice(&read(root, "PHYSICAL.json")).unwrap();
    for (ix, (size, d)) in [("0.1B", 1024_usize), ("0.5B", 2048), ("1B", 2560)]
                           .into_iter().enumerate() {
        for s in 0..5_usize {
            let folder = root.join(format!("{size}.s{s}"));
            let other = root.join(format!("{size}.s{}", (s+1)%5));
            let case: Value = serde_json::from_slice(&read(&folder, "edit.json")).unwrap();
            let (proof, wire, negative) = import(&folder, &case);
            let patch = numeric(root, &folder, size, d, s, &case, &native["results"][ix],
                                &physical["profiles"][ix]);
            let b = proof.binding();
            let specs: Vec<_> = proof.shards().iter().map(|shard| shard.spec.clone()).collect();
            for stale in [1_u64, 3] {
                let mut wrong = b.clone();
                wrong.target_generation = Generation::new(stale).unwrap();
                assert_eq!(decode_pft_parameter_shards_v1(&wrong, &specs, &wire).err(),
                           Some(Shard::BindingMismatch));
            }
            let mut wrong = b.clone();
            wrong.base_checkpoint_digest = patch;
            assert_eq!(decode_pft_parameter_shards_v1(&wrong, &specs, &wire).err(),
                       Some(Shard::BindingMismatch));
            let adjacent = read(&other, "edit.bin");
            // V1 shard transport alone intentionally omits operation and dataset.
            assert!(decode_pft_parameter_shards_v1(b, &specs, &adjacent).is_ok());
            let bias = vec![read(&folder, "p0.f32"), read(&other, "p1.f32")];
            assert_eq!(stream(b, &specs, &wire, &bias, false).err(), Some(Shard::PayloadMismatch));
            assert_eq!(decode_pft_boundary_handoff_v1(&b.operation_id, &read(&other,"handoff.bin")).err(),
                       Some(Boundary::RequestMismatch));
            let rejections = admission(&folder, &case, &proof, wire);
            println!("{}", json!({"size":size,"successes":s,"manifest":proof.manifest_digest().to_string(),
                "handoff":case["handoff"],"patch":patch.to_string(),"q24_probes":9,
                "stream_rejections":negative,"boundary_rejections":rejections,
                "cross_rejections":5,"sibling_layout_accepted":true,
                "target_generation":b.target_generation.get(),"prepared_offline":true,
                "published":false,"activated":false}));
        }
    }
}
