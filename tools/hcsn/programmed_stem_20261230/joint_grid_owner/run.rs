pub fn run(
    pages: &[Control; 5],
    cases: &[Case],
    detector: Digest32,
    ingress: Digest32,
    mode: &str,
) -> Value {
    // Host replays only the accepted changes, with the historical explicit rollback.
    // Index three is the declined unconditional-tap trial.
    let plan = [0usize, 1, 2, 4, 2];
    let cold = mode == "cold";
    assert_eq!(cases.len(), 12);
    let mut steps = vec![];
    let mut edits = vec![];
    let mut neurons = vec![];
    let mut pending = pages[0].bytes.clone();
    for (i, &k) in plan.iter().enumerate() {
        let g = (i + 1) as u64;
        let c = &pages[k];
        let name = format!("g-{g}.q24");
        if !cold {
            assert_eq!(pending, c.bytes);
            let mut raw = file(&name, true);
            raw.write_all(&pending).unwrap();
            raw.sync_all().unwrap();
        }
        let raw = std::fs::read(&name).unwrap();
        let h = c.make(g, &raw);
        let s = spec(c, &h, CellUpdateModeV1::OutcomeProposal);
        let mut owner = open(g, &s, !cold).unwrap();
        let record = replay(g, c, &h, &s, &mut owner, cases, cold, true);
        assert_eq!(record["review"]["agreement_rule"], "Pass");
        assert_eq!(record["review"]["unmeasured_metric_host_rejected"], true);
        let spikes = neuron::run(g, c, &h, &s, cases, cold);
        if !cold {
            assert_eq!(spikes["actions"], record["actions"]);
        }
        neurons.push(spikes);
        steps.push(record);
        if !cold && i + 1 < plan.len() {
            let next = &pages[plan[i + 1]];
            let (bytes, proof) = proposal::propose(&owner, &s, c, &h, next);
            assert_eq!(bytes, next.bytes);
            pending = bytes;
            edits.push(proof);
        }
    }
    let a = &steps[2];
    let b = &steps[3];
    let back = &steps[4];
    for field in ["trace", "weights", "actions", "path", "drives", "page"] {
        assert_eq!(a[field], back[field]);
    }
    for field in ["bundle", "states", "definition", "head"] {
        assert_ne!(a[field], back[field]);
    }
    assert_ne!(a["actions"], b["actions"]);
    let equal: Vec<_> = (0..cases.len())
        .map(|k| a["path"][k] == b["path"][k])
        .collect();
    assert_eq!(equal.iter().position(|&v| !v), Some(3));
    if !cold {
        assert_eq!(neurons[2]["eligibility"], neurons[4]["eligibility"]);
        assert_ne!(neurons[2]["eligibility"], neurons[3]["eligibility"]);
    }
    let stamp = witness::seal(ingress, detector, &steps, cold);
    json!({"steps":steps,"edits":edits,"neurons":neurons,"trajectory_equal":equal,
   "weight_rejections":if cold{0}else{8},"metric_rejections":5,
   "detector":detector.to_string(),"seal":stamp,"seal_bit_rejections":68*8})
}

// Two authorized synthetic histories give identical source traces but different grid traces.
// The two branches use fresh journals; an operation digest is never treated as numeric state.
pub fn fork(pages: &[Control; 5]) -> Value {
    let mut branches = vec![];
    for (node, &k) in [2usize, 4].iter().enumerate() {
        let c = &pages[k];
        let g = 11 + node as u64;
        let h = c.make(g, &c.bytes);
        let s = spec(c, &h, CellUpdateModeV1::OutcomeProposal);
        let mut records = vec![];
        for (b, sgn) in [1i32, -1].into_iter().enumerate() {
            let branch = |z: i32, t: i32| {
                let mut row = vec![0u8];
                for value in [z, z, t] {
                    row.extend_from_slice(&value.to_le_bytes());
                }
                Case::from(&row)
            };
            let mut rows = [branch(64, 64); 12];
            rows[0] = branch(0, 0);
            rows[1] = branch(sgn * 129, sgn * 128);
            // Distinct backing files; the physical generation in the definition stays g.
            let name = format!("fork-{g}-{b}");
            let mut owner = Journal::open(
                file(&name, true),
                witness(&name, g, true),
                vec![s.clone()],
                MAX,
            )
            .unwrap();
            let run = replay(g, c, &h, &s, &mut owner, &rows, false, true);
            let cp = owner.snapshot(&s.scope).unwrap().checkpoint.unwrap();
            let q = cp.trace_q61()[0];
            let gap = (320i128 << 37) - q;
            assert_eq!(gap, i128::from(k == 2 || b == 1));
            records.push(
                json!({"actions":run["actions"],"path":run["path"],"owner":run["states"],
        "distance_q61_from_320":gap as i64,"trace0_q24":cp.trace_q24().next().unwrap()}),
            );
        }
        let same_path = records[0]["path"] == records[1]["path"];
        assert_eq!(same_path, k == 2);
        assert_ne!(records[0]["owner"], records[1]["owner"]);
        if k == 4 {
            assert_ne!(records[0]["actions"], records[1]["actions"]);
        }
        for rec in &mut records {
            rec.as_object_mut().unwrap().remove("path");
        }
        branches.push(json!({"version":k,"numeric_path_equal":same_path,"branches":records}));
    }
    json!(branches)
}
