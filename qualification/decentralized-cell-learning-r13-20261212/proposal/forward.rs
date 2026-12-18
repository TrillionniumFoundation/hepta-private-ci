//! Offline qualification using the pinned production libraries. No executor authority.
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::error::Error;

const BASE: &[u8] = b"r12.local.synchronized-bits-22.v1";
const ADAPTER: &[u8] = b"r13.identity.lsb22.q24";
const CELL: &str = "r12-telecom-proposal";
const ORDER: [&str; 5] = ["stress", "left", "right", "fused", "conditional"];
type Fallible<T> = Result<T, Box<dyn Error>>;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("known fixture id")
}
fn hash(data: &[u8]) -> Digest32 {
    Digest32::of_bytes(data)
}
fn artifact(name: &str, data: &[u8]) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: id(name),
        content_digest: hash(data),
        manifest_digest: Digest32::of_parts(&[b"r13.manifest.", name.as_bytes(), data]),
        compatibility_digest: hash(b"r13.bits22.v1"),
        encoded_size_bytes: data.len() as u64,
    }
}
fn bundle(
    parent: Option<&CellParameterBundleV1>,
    scope: Digest32,
    g: u64,
    raw: &[u8],
) -> Fallible<CellParameterBundleV1> {
    let shared_base = artifact("base", BASE);
    let adapter = CellComponentRefV1 {
        component_id: id("identity"),
        mode: if parent.is_some() {
            CellComponentModeV1::Cloned
        } else {
            CellComponentModeV1::Reinitialized
        },
        artifact: artifact("adapter", ADAPTER),
        source_artifact_digest: parent.map(|p| p.adapter.artifact.content_digest),
        compatibility_digest: hash(ADAPTER),
    };
    let head = CellComponentRefV1 {
        component_id: id(&format!("head:{g}")),
        mode: CellComponentModeV1::Reinitialized,
        artifact: artifact(&format!("tensor:{g}"), raw),
        source_artifact_digest: None,
        compatibility_digest: hash(b"r13.18x22.q24"),
    };
    let artifact_manifest = CellArtifactManifestV1::from_entries(
        id(&format!("manifest:{g}")),
        vec![
            shared_base.clone(),
            adapter.artifact.clone(),
            head.artifact.clone(),
        ],
    )?;
    let mut b = CellParameterBundleV1 {
        bundle_id: id(&format!("bundle:{g}")),
        identity: CellIdentityV1 {
            cell_id: id(CELL),
            child_id: id(&format!("child:{g}")),
            generation: Generation::new(g)?,
            scope_digest: scope,
            lineage_digest: Digest32::ZERO,
        },
        parent_predecessor: parent.map(|p| CellBundlePredecessorV1 {
            bundle_id: p.bundle_id.clone(),
            bundle_digest: p.bundle_digest,
            generation: p.identity.generation,
            lineage_digest: p.identity.lineage_digest,
        }),
        shared_base,
        adapter,
        head,
        state_schema_digest: hash(b"r13.synchronized"),
        optimizer_lineage_digest: hash(b"r13.frozen"),
        artifact_manifest,
        rollback_target: None,
        bundle_digest: Digest32::ZERO,
    };
    b.seal()?;
    Ok(b)
}
struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}

fn accessible(w: u32) -> bool {
    matches!(w & 7, 1 | 2 | 4)
        && (w & 96 != 96 || w & 4 != 0)
        && ((w & (1 << 21) != 0) == (w & 0xa0070 != 0))
}
fn action(logits: &[i64]) -> u16 {
    let m = logits
        .iter()
        .enumerate()
        .fold(0u16, |m, (j, x)| m | (u16::from(*x > 0) << j));
    if m & 16384 != 0 {
        16384
    } else {
        m | ((m & 32768) >> 2)
    }
}
fn guarded(w: u32, m: u16) -> u16 {
    let conflict = if w & 4 != 0 { 45 } else { 47 };
    if m & 45056 == 40960 && m & conflict != 0 {
        m & !8192
    } else {
        m
    }
}
fn run(b: &CellParameterBundleV1, raw: &[u8]) -> Fallible<(Digest32, Digest32, Digest32)> {
    b.validate()?;
    if raw.len() != 3312
        || hash(raw) != b.head.artifact.content_digest
        || hash(ADAPTER) != b.adapter.artifact.content_digest
        || hash(BASE) != b.shared_base.content_digest
    {
        return Err("bundle content mismatch".into());
    }
    let data = raw
        .chunks_exact(8)
        .map(|v| i64::from_be_bytes(v.try_into().expect("exact chunk")))
        .collect::<Vec<_>>();
    let (weights, bias) = data.split_at(396);
    let g = b.identity.generation;
    let enc = b.shared_base.content_digest;
    let cell = &b.identity.cell_id;
    let digest = canonical_cell_head_digest_v1(cell, g, enc, 22, 16, weights, bias, 0);
    let head = CellHeadV1::new(
        cell.clone(),
        g,
        enc,
        digest,
        22,
        16,
        weights.to_vec(),
        bias.to_vec(),
        0,
    )?;
    let mut owner = SharedEncoderOwnerV1::new(enc, g, Identity)?;
    let mut outputs = Vec::new();
    let mut guards = Vec::new();
    for w in (0..1u32 << 22).filter(|w| accessible(*w)) {
        let x = (0..22)
            .map(|j| i64::from((w >> j) & 1) << 24)
            .collect::<Vec<_>>();
        let request = SharedEncoderRequestV1 {
            request_id: id(&format!("request:{w}")),
            generation: g,
            encoder_digest: enc,
            input_digest: canonical_shared_encoder_input_digest_v1(&x),
            input_features_q24: x,
        };
        let batch = owner.encode_for_cells(&request, std::slice::from_ref(cell))?;
        let out = head.evaluate(&batch)?;
        assert_eq!(
            (out.value_q24, out.uncertainty_q24, out.abstain),
            (0, 0, false)
        );
        let m = action(&out.action_logits_q24);
        outputs.extend(m.to_le_bytes());
        guards.extend(guarded(w, m).to_le_bytes());
    }
    assert_eq!(outputs.len(), 655360 * 2);
    Ok((digest, hash(&outputs), hash(&guards)))
}

fn main() -> Fallible<()> {
    let scope = hash(b"r13.shadow");
    let mut owner = CellParameterBundleOwnerV1::new(scope)?;
    let mut guard = Digest32::ZERO;
    let mut bank = std::collections::HashMap::new();
    for (i, name) in ORDER.iter().enumerate() {
        let g = i as u64 + 1;
        let raw = std::fs::read(format!("fixtures/{name}.q24"))?;
        let b = bundle(owner.current(), scope, g, &raw)?;
        let before = owner.head_digest();
        let receipt = owner.append(before, b.clone())?;
        assert_eq!(
            owner.append(before, b)?.disposition,
            CellParameterBundleAppendDispositionV1::IdempotentReplay
        );
        assert_eq!(receipt.head_digest, owner.head_digest());
        let current = owner.current().ok_or("absent head")?;
        let mut bad = raw.clone();
        bad[0] ^= 1;
        assert!(run(current, &bad).is_err());
        bank.insert(hash(&raw), raw);
        let (h, actions, guarded) = run(current, &bank[&current.head.artifact.content_digest])?;
        println!("{g} {name} {h} {actions}");
        if g == 5 {
            guard = guarded;
        }
    }
    let before = owner.head_digest();
    let target = id("bundle:4");
    owner.rollback_to_old_bundle(before, &target, id("restore:6"))?;
    assert_eq!(
        owner
            .rollback_to_old_bundle(before, &target, id("restore:6"))?
            .disposition,
        CellParameterBundleAppendDispositionV1::IdempotentReplay
    );
    assert!(matches!(
        owner.rollback_to_old_bundle(before, &target, id("stale")),
        Err(CellParameterBundleErrorV1::CasConflict)
    ));
    assert_eq!(owner.records().len(), 6);
    let current = owner.current().ok_or("missing restored head")?;
    assert_eq!(current.identity.generation.get(), 6);
    assert_eq!(
        current.head.artifact.content_digest,
        owner.records()[3].head.artifact.content_digest
    );
    let (h, actions, _) = run(current, &bank[&current.head.artifact.content_digest])?;
    println!("6 fused {h} {actions}");
    println!("guard {guard}");
    Ok(())
}
