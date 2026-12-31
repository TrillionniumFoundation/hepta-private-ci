//! Independent native sparse neuron. Compare its committed signal to the temporal cell.
use crate::journal::{Local, Spec, file};
use crate::*;
use codex_hepta_neuron::*;
use serde_json::Value;
type Runtime = NeuronRuntime<FileAnchorWitnessStore>;
const CAP: usize = 64;
fn scope() -> JournalScope {
    let b = b"subject";
    let mut s = b"hepta.neuron.subject-scope.v1".to_vec();
    s.extend_from_slice(&(b.len() as u32).to_be_bytes());
    s.extend_from_slice(b);
    JournalScope {
        scope_digest: hash(&s),
        objective_digest: tag("objective"),
    }
}
fn binding(s: &Spec, other_weights: bool) -> NeuronRuntimeBindingV2 {
    let mut cfg = s.definition.runtime.clone();
    let native = SparseConfig {
        model_digest: cfg.head_digest,
        normalization_digest: cfg.normalization_digest,
        generation: cfg.generation,
        width: 5,
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 4,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: 0,
        eligibility_decay_q24: Q / 2,
    };
    cfg.native_config_digest = native.digest().unwrap();
    if other_weights {
        cfg.weights_digest = tag("different-weights");
    }
    NeuronRuntimeBindingV2::new(native, cfg).unwrap()
}
fn open(g: u64, s: &Spec, cold: bool, wrong: bool) -> Result<Runtime, NeuronRuntimeError> {
    let name = format!("spike-{g}");
    let binding = binding(s, wrong);
    let witness = FileAnchorWitnessStore::open(
        file(&format!("{name}.anchor"), !cold),
        scope(),
        generation(g),
        CAP,
    )
    .unwrap();
    let journal = file(&name, !cold);
    let record = file(&format!("{name}.binding"), !cold);
    if cold {
        let anchor = witness.current().unwrap().unwrap();
        Runtime::recover_bound_v2(journal, record, scope(), CAP, binding, anchor, witness)
    } else {
        Runtime::bootstrap_bound_v2(journal, record, scope(), CAP, binding, witness)
    }
}
fn tick(
    rt: &mut Runtime,
    model: &mut Local<'_>,
    c: &Control,
    v: Case,
    index: u64,
    g: u64,
) -> NeuronRuntimeOutputV1 {
    let checkpoint_digest = rt
        .current_anchor()
        .unwrap()
        .map_or(Digest32::ZERO, |x| x.checkpoint_digest);
    let x = v.features(c);
    let input = NeuronTickInputV1 {
        tick_id: id(&format!("tick-{index}")),
        subject_id: id("subject"),
        logical_sequence: index,
        monotonic_time_micros: index * 1_000_000,
        checkpoint_digest,
        input_feature_digest: canonical_feature_vector_digest_v1(&x),
        feature_vector_q24: x,
        objective_digest: tag("objective"),
        ndu_snapshot_digest: tag("frozen"),
        body_generation: Some(g),
        modulator_digest: None,
    };
    let mut adapter = InferenceControlModelPort::new(model);
    assert_eq!(
        rt.tick(&mut adapter, input.clone()).err(),
        Some(NeuronRuntimeError::MissingFinalUseAuthorization)
    );
    let out = rt.tick_with_inference_control(&mut adapter, input).unwrap();
    let anchor = rt.current_anchor().unwrap().unwrap();
    assert_eq!(anchor.sequence, index);
    assert_eq!(anchor.checkpoint_digest, out.tick.checkpoint_after);
    assert!(!out.signal.abstain && !out.signal.authority.grants_any());
    assert_eq!(
        out.tick.active_indices,
        vec![head::decision(v.oracle(c)) as u32]
    );
    // Safety of local readback only. This does not publish the DTO.
    let _ = rt
        .canonical_checkpoint(&out.tick, 4_000_000_000_000)
        .unwrap();
    out
}
pub fn run(g: u64, c: &Control, h: &CellHeadV1, s: &Spec, rows: &[Case], cold: bool) -> Value {
    if cold {
        assert_eq!(
            open(g, s, true, true).err(),
            Some(NeuronRuntimeError::Binding(
                NeuronRuntimeBindingErrorV2::Mismatch
            ))
        );
    }
    let mut rt = open(g, s, cold, false).unwrap();
    let binding = rt.runtime_binding_v2().unwrap().tuple_digest();
    assert_eq!(binding, self::binding(s, false).tuple_digest());
    let mut model = Local {
        head: h,
        cfg: &s.definition.runtime,
        calls: 0,
        scaled: true,
    };
    if cold {
        let anchor = rt.current_anchor().unwrap().unwrap();
        assert_eq!(anchor.sequence, rows.len() as u64);
        let extra = tick(&mut rt, &mut model, c, rows[0], anchor.sequence + 1, g);
        assert_eq!(model.calls, 1);
        return json!({"binding":binding.to_string(),"recovered":anchor.checkpoint_digest.to_string(),
      "next":extra.tick.checkpoint_after.to_string(),"changed_weights_rejected":true});
    }
    let mut chosen = String::new();
    let mut values = vec![];
    for (k, &v) in rows.iter().enumerate() {
        let o = tick(&mut rt, &mut model, c, v, k as u64 + 1, g);
        chosen.push((b'0' + o.tick.active_indices[0] as u8) as char);
        values.extend(o.signal.signals_q24.iter().flat_map(|n| n.to_le_bytes()));
    }
    let a = rt.current_anchor().unwrap().unwrap();
    let e = rt.current_eligibility_sample().unwrap().unwrap();
    assert_eq!(a.checkpoint_digest, e.checkpoint_digest());
    let eligibility: Vec<u8> = e
        .eligibility_q24()
        .iter()
        .flat_map(|n| n.to_le_bytes())
        .collect();
    assert_eq!(model.calls, rows.len());
    json!({"binding":binding.to_string(),"anchor":a.checkpoint_digest.to_string(),"actions":chosen,
 "signals":hash(&values).to_string(),"eligibility":hash(&eligibility).to_string()})
}
