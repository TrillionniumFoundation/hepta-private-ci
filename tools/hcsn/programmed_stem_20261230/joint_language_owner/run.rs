pub fn exercise(g: u64, c: &Control, h: &Readout, cases: &[Case], cold: bool) -> Value {
    let s = spec(c, h, CellUpdateModeV1::InferenceOnly);
    let d = &s.definition;
    let mut j = open(g, &s, !cold).unwrap();
    let mut local = Local {
        head: h,
        cfg: &d.runtime,
        calls: 0,
    };
    let mut actions = vec![];
    let mut states = vec![];
    let mut drives = vec![];
    let mut previous = Digest32::ZERO;
    if !cold {
        let mut op = input(&s, 0, &cases[0].features(c));
        op.source_frontier = tag("unrelated-source");
        let time = op.monotonic_micros;
        assert_eq!(
            prepare_cell_step(d, &j, &Encoder, op, time).err(),
            Some(CellExecutionError::StaleSource)
        );
    }
    for (i, v) in cases.iter().enumerate() {
        let op = input(&s, i, &v.features(c));
        let at = op.monotonic_micros;
        if !cold {
            let p = prepare_cell_step(d, &j, &Encoder, op.clone(), at).unwrap();
            let t = infer_cell_with_clock(p, &mut j, &mut local, || at).unwrap();
            let next = decide_cell(t, at).unwrap();
            let result = commit_cell_step(&mut j, next, at).unwrap();
            assert_eq!(result.checkpoint_before, previous);
        }
        let CellStepEntryV1::Replayed(r) =
            enter_cell_step(d, &mut j, &Encoder, op.clone(), at).unwrap()
        else {
            panic!("missing receipt")
        };
        assert_eq!(
            r.semantic_request_digest,
            canonical_cell_step_request_digest_v1(d, &op).unwrap()
        );
        assert_eq!(r.checkpoint_before, previous);
        assert_eq!(r.source_frontier, c.page);
        assert_eq!(r.bundle_digest, d.bundle_digest);
        assert!(!r.authority.grants_any() && !r.deadline_exceeded);
        previous = r.checkpoint_after;
        let winner = d
            .candidates
            .iter()
            .position(|u| u.candidate_id == r.selected_candidate)
            .unwrap();
        assert!(winner < 255);
        actions.push(winner as u8);
        states.extend_from_slice(r.checkpoint_after.as_array());
        drives.extend(
            r.representation
                .drive_q24
                .iter()
                .flat_map(|n| n.to_le_bytes()),
        );
    }
    assert_eq!(local.calls, if cold { 0 } else { cases.len() });
    let cp = j.snapshot(&s.scope).unwrap().checkpoint.unwrap();
    assert_eq!(cp.sequence(), cases.len() as u64);
    assert_eq!(cp.digest(), previous);
    let trace: Vec<u8> = cp
        .trace_q61()
        .iter()
        .flat_map(|n| n.to_le_bytes())
        .collect();
    let spike = neuron::run(g, c, h, &s, cases, cold);
    let mut qs = Vec::new();
    if !cold {
        assert_eq!(spike["actions"], hash(&actions).to_string());
        for v in cases {
            qs.extend(
                h.distribution(&v.features(c))
                    .iter()
                    .flat_map(|n| n.to_le_bytes()),
            );
        }
    }
    json!({"version":g,"authority":false,"calls":local.calls,"replayed":cases.len(),
        "proof":{"rows":h.len(),"table":hash(&c.bytes).to_string(),"frontier":c.page.to_string(),
          "definition":d.semantic_digest().unwrap().to_string(),"states":hash(&states).to_string(),
          "trace":hash(&trace).to_string(),"drives":hash(&drives).to_string(),
          "actions":hash(&actions).to_string(),"spike":spike},
         "q44":hash(&qs).to_string()})
}

pub fn extend(g: u64, c: &Control, h: &Readout, v: Case) -> Value {
    let s = spec(c, h, CellUpdateModeV1::InferenceOnly);
    let d = &s.definition;
    let mut j = open(g, &s, false).unwrap();
    let before = j.snapshot(&s.scope).unwrap().checkpoint.unwrap();
    let age = before.sequence();
    let mut model = Local {
        head: h,
        cfg: &d.runtime,
        calls: 0,
    };
    let op = input(&s, age as usize, &v.features(c));
    let at = op.monotonic_micros;
    let p = prepare_cell_step(d, &j, &Encoder, op.clone(), at).unwrap();
    let t = infer_cell_with_clock(p, &mut j, &mut model, || at).unwrap();
    let decided = decide_cell(t, at).unwrap();
    let r = commit_cell_step(&mut j, decided, at).unwrap();
    assert_eq!(r.checkpoint_before, before.digest());
    assert_eq!(model.calls, 1);
    assert!(!r.authority.grants_any() && !r.deadline_exceeded);
    let winner = d
        .candidates
        .iter()
        .position(|u| u.candidate_id == r.selected_candidate)
        .unwrap();
    let spike = neuron::extend(g, c, h, &s, v, age);
    assert_eq!(winner, spike as usize);
    let drive: Vec<u8> = r
        .representation
        .drive_q24
        .iter()
        .flat_map(|v| v.to_le_bytes())
        .collect();
    let q: Vec<u8> = h
        .distribution(&v.features(c))
        .iter()
        .flat_map(|v| v.to_le_bytes())
        .collect();
    json!({"before":age,"after":age+1,"authority":false,"actions":hash(&[spike]).to_string(),
         "drives":hash(&drive).to_string(),"q44":hash(&q).to_string()})
}
