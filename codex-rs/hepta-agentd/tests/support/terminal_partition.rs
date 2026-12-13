//! Partitioned owner tests with local qualification fixtures.
use super::*;

pub(super) fn state_receipt(state: &str) -> CandidateSetCompletenessReceiptV1 {
    let mut input = decision().completeness;
    input.state_digest = digest(state);
    input
}

pub(super) fn collect_state(
    owner: &mut LedgerWriter,
    prefix: &str,
    selected: &str,
    value: i64,
    state: &str,
    support_digest: Digest32,
) {
    let mut request = decision();
    request.completeness.state_digest = digest(state);
    request.support_digest = support_digest;
    request.record_id = id(&format!("{prefix}.decision"));
    request.episode_id = id(&format!("{prefix}.episode"));
    request.selected_candidate_id = id(selected);
    let signed = sign(
        owner.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).unwrap(),
    );
    let predecessor = owner.witness_frontier().unwrap().anchor.chain_digest;
    let receipt = owner
        .append_decision(predecessor, request, &signed, 50)
        .unwrap();
    let mut observed = outcome(
        &format!("{prefix}.result-record"),
        &format!("{prefix}.result"),
        None,
        value,
    );
    observed.episode_id = id(&format!("{prefix}.episode"));
    let signed = sign(
        owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    owner
        .append_outcome(receipt.chain_digest, observed, &signed, 50)
        .unwrap();
}

#[test]
fn partitioned_owner_binds_receipts_and_revalidates_corrections() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer_with_limit(4096);
    let states = [state_receipt("easy"), state_receipt("hard")];
    for state in ["easy", "hard"] {
        for action in ["abstain", "read"] {
            let correct = (state == "hard") == (action == "read");
            let prefix = format!("{state}-{action}");
            collect_state(
                &mut owner,
                &prefix,
                action,
                if correct { FixedQ32::ONE.raw() } else { 0 },
                state,
                digest(&prefix),
            );
        }
    }
    let dataset = freeze(&owner, "partition.complete");
    let build = |s: &[CandidateSetCompletenessReceiptV1]| {
        freeze_partitioned_terminal_cell_from_owner_v2(&owner, &dataset, profile(1), s, 50)
    };
    assert!(build(&states[..1]).is_err());
    assert!(build(&[states[0].clone(), states[0].clone()]).is_err());
    assert!(build(&[states[0].clone(), state_receipt("other")]).is_err());
    let mut changed = states.clone();
    changed[1].grammar_digest = digest("unrelated-grammar");
    assert!(build(&changed).is_err());
    let pending = build(&states).unwrap();
    let trained = fit_terminal_cell_from_owner_v1(&owner, pending.clone(), 50).unwrap();
    let reversed = build(&[states[1].clone(), states[0].clone()]).unwrap();
    assert_eq!(
        trained.artifact_digest,
        fit_terminal_cell_from_owner_v1(&owner, reversed, 50)
            .unwrap()
            .artifact_digest
    );
    let missing = build(&[
        states[0].clone(),
        states[1].clone(),
        state_receipt("unknown"),
    ])
    .unwrap();
    assert!(fit_terminal_cell_from_owner_v1(&owner, missing, 50).is_err());
    let pooled = freeze_terminal_cell_from_owner_v1(&owner, &dataset, profile(1), 50).unwrap();
    let pooled = fit_terminal_cell_from_owner_v1(&owner, pooled, 50).unwrap();
    assert_eq!(pooled.cells[0].mean_target, pooled.cells[1].mean_target);
    assert_ne!(
        trained.training_profile_digest,
        pooled.training_profile_digest
    );
    let mut registry = artifacts::ArtifactRegistry::new();
    let loaded = persist_reload(&fixture.root, &mut registry, &trained, None);
    for (state, expected) in [("easy", FixedQ32::ZERO), ("hard", FixedQ32::ONE)] {
        let prediction = loaded
            .predict(&id(&digest(state).to_string()), &id("read"))
            .unwrap();
        assert_eq!(prediction.value, expected);
        assert!(!prediction.authority.grants_any());
    }
    let mut correction = outcome(
        "revised.record",
        "revised.result",
        Some("hard-read.result"),
        0,
    );
    correction.episode_id = id("hard-read.episode");
    let signed = sign(
        owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&correction),
    );
    let head = owner.witness_frontier().unwrap().anchor.chain_digest;
    owner.append_outcome(head, correction, &signed, 50).unwrap();
    assert!(fit_terminal_cell_from_owner_v1(&owner, pending, 50).is_err());
}

#[test]
#[ignore = "requires an explicit HEPTA_R8_PANEL numeric two-action fixture"]
fn partitioned_owner_intent_panel() {
    let panel = std::fs::read_to_string(std::env::var("HEPTA_R8_PANEL").unwrap()).unwrap();
    let states = [state_receipt("easy"), state_receipt("hard")];
    for source in ["bank", "clinc"] {
        let fixture = Fixture::new();
        let mut owner = fixture.writer_with_limit(4096);
        let rows: Vec<Vec<_>> = panel
            .lines()
            .map(|s| s.split_whitespace().collect::<Vec<_>>())
            .filter(|r| r[0] == source)
            .collect();
        // Two separate deterministic episodes per item. Both outcomes are observable here.
        let mut count = 0;
        for r in rows.iter().filter(|r| r[1] == "val") {
            for (action, column, fee) in [("abstain", 3, 0), ("read", 4, 1)] {
                let target =
                    (50 * r[column].parse::<i64>().unwrap() - fee) * (FixedQ32::ONE.raw() / 50);
                collect_state(
                    &mut owner,
                    &format!("item-{count}"),
                    action,
                    target,
                    r[2],
                    digest(&format!("{source}-{}", r[5])),
                );
                count += 1;
            }
        }
        assert_eq!(count, 192);
        let data = freeze(&owner, "intent.partition");
        let cut = owner.witness_frontier().unwrap();
        drop(owner);
        let owner = fixture.recover_writer(4096, cut);
        let mut plan = profile(1);
        plan.minimum_samples_per_action = 48;
        plan.sensor_id = id("margin-at-half");
        let pending =
            freeze_partitioned_terminal_cell_from_owner_v2(&owner, &data, plan, &states, 50)
                .unwrap();
        let trained = fit_terminal_cell_from_owner_v1(&owner, pending, 50).unwrap();
        let mut registry = artifacts::ArtifactRegistry::new();
        let loaded = persist_reload(&fixture.root, &mut registry, &trained, None);
        let mut n = 0;
        let mut paid = 0;
        let mut correct = 0;
        let mut base = 0;
        let mut robust_paid = 0;
        let mut robust_correct = 0;
        for r in rows.iter().filter(|r| r[1] == "test") {
            let sensor = id(&digest(r[2]).to_string());
            let fast = loaded.predict(&sensor, &id("abstain")).unwrap();
            let slow = loaded.predict(&sensor, &id("read")).unwrap();
            assert!(!fast.authority.grants_any() && !slow.authority.grants_any());
            let choose = usize::from(slow.value > fast.value);
            // A replacement of one paired label can lower total advantage by two.
            // Allow two more fixed-point units per row for mean rounding.
            let difference = i128::from(slow.value.raw()) - i128::from(fast.value.raw());
            let guarded = usize::from(48 * (difference - 2) > 2 * i128::from(FixedQ32::ONE.raw()));
            robust_paid += guarded;
            robust_correct += r[3 + guarded].parse::<usize>().unwrap();
            n += 1;
            paid += choose;
            correct += r[3 + choose].parse::<usize>().unwrap();
            base += r[3].parse::<usize>().unwrap();
        }
        println!("R8 guarded {source} correct={robust_correct} paid={robust_paid}");
        assert_eq!(
            (robust_correct, robust_paid),
            match source {
                "bank" => (2780, 564),
                _ => (4155, 618),
            }
        );
        println!(
            "R8 {source} train={count} test={n} base={base} correct={correct} paid={paid} digest={}",
            trained.artifact_digest
        );
        assert_eq!(
            (n, base, correct, paid),
            match source {
                "bank" => (3072, 2712, 2780, 3072),
                _ => (4498, 4103, 4155, 618),
            }
        );
    }
}
