// Local harness entry point. Prepend the unmodified declarations of plastic_port.rs.
fn main() {
    let spec: Spec = read();
    let scope = CellScopeV1 {
        agent_id: id("local"),
        cell_id: id("hia-plasticity"),
        run_id: id("frozen-diagnostic"),
        principal_digest: d("unverified local research host only"),
    };
    let def = bind(&spec, &scope);
    let frontier: Digest32 = spec.observations.parse().unwrap();
    let cold = open(&def, &scope, frontier).unwrap();
    let encoder = CellRoleEncoderV1(&Encoder);
    let mut previous = Digest32::ZERO;
    assert_eq!(cold.snapshot(&scope).unwrap().checkpoint.unwrap().sequence(), N as u64);
    for i in 0..N {
        let row: Value = read();
        let observation = row["observation"].as_str().unwrap().to_string();
        let value: Value = serde_json::from_str(&observation).unwrap();
        let n = value["case"]["loss"].as_array().unwrap().len();
        assert_eq!(n, 8);
        let clock = row["clock"].as_u64().unwrap();
        let step = CellStepInputV1 {
            operation_id: id(&format!("observation-{i}")),
            scope: scope.clone(),
            source_frontier: frontier,
            objective_digest: def.native.role().objective_digest,
            ndu_snapshot_digest: d("isolated observation only"),
            monotonic_micros: clock,
            deadline_micros: clock + 10_000_000,
            observation: observation.into_bytes(),
            candidates: def.candidates.iter().enumerate().map(|(j, c)| CellCandidateMaskV1 {
                candidate_id: c.candidate_id.clone(),
                allowed: j < n || j == WIDTH - 1,
            }).collect(),
        };
        let CellStepEntryV1::Replayed(receipt) =
            enter_cell_step(&def, &cold, &encoder, step.clone(), clock).unwrap()
        else { panic!("unexpected fresh inference") };
        assert_eq!(receipt.authority, DENY);
        assert!(!receipt.deadline_exceeded);
        assert_eq!(receipt.checkpoint_before, previous);
        previous = receipt.checkpoint_after;
        assert_ne!(previous, Digest32::ZERO);
        assert_eq!(receipt.operation_digest.to_string(), row["request"].as_str().unwrap());
        assert_eq!(receipt.selected_candidate, id(&format!("slot-{}", row["slot"].as_u64().unwrap())));
        let cost = &receipt.cost;
        assert_eq!(cost.model_latency_micros, row["cost"]["latency"].as_u64().unwrap());
        assert_eq!(cost.queue_age_micros, row["cost"]["queue"].as_u64().unwrap());
        assert_eq!(cost.resident_bytes, row["cost"]["rss"].as_u64().unwrap());
        assert_eq!(cost.transient_allocation_bytes, row["cost"]["transient"].as_u64().unwrap());
        assert_eq!(cost.checkpoint_bytes, row["cost"]["state"].as_u64().unwrap());
        let artifact: Digest32 = row["artifact"].as_str().unwrap().parse().unwrap();
        let evidence = def.role_evidence_digest(&cold, &step, artifact).unwrap();
        assert_eq!(evidence.to_string(), row["subject"].as_str().unwrap());
        let mut wrong = step.clone();
        wrong.observation.push(b' ');
        assert!(enter_cell_step(&def, &cold, &encoder, wrong, clock).is_err());
    }
    send(json!({"cold_replayed":N,"observations_rejected":N,"matched_costs":5*N,
                "matched_subjects":N,"model_calls":0,"authority":"DENY_ALL"}));
}
