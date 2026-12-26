//! Linux research-only learning controller. No daemon registration or user-task authority.
//! Local file readbacks and actors are private to this run, without production trust.
use codex_hepta_learning_artifacts::LearningIterationCoordinatorV1 as Coordinator;
use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Obs;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

#[path = "cell_observed/handoff.rs"]
mod handoff;
#[path = "cell_observed/reduce.rs"]
mod reduce;
#[path = "cell_observed/store.rs"]
mod store;

use store::Run;
use store::now;
use store::read;
use store::record;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("local identifier")
}
fn pin(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn initial(run: &Run, code: Digest32) -> CellCompatibilityBundleV1 {
    run.port("init");
    let policy = reduce::words(&run.root.join("init.bin"));
    assert_eq!(policy.len(), 320);
    for (i, &v) in policy.iter().enumerate() {
        let t = i % 80 / 10;
        let view = i / 80;
        assert_eq!(v, if t <= [6, 5, 5, 5][view] { 8 << 14 } else { 0 });
    }
    CellCompatibilityBundleV1 {
        artifact_id: id("fashion:source"),
        generation: Generation::new(1).expect("version"),
        components: CellBundleComponentsV1 {
            base: code,
            organ_adapter: None,
            cell_adapter: Some(run.digest("init.bin")),
            heads: pin("four views x eight maxima x ten winning classes"),
            composition: pin("seven neighbors; integer gate at seven"),
            encoder: Digest32::of_bytes(&read(&run.libs.join("vote_encoder.so"))),
            tokenizer: pin("784 unsigned pixels; 28 by 28"),
            normalizer: pin("identity"),
            calibration: pin("Brier 98, price 7"),
            numeric_profile: pin("little endian i64 Q14"),
            output_schema: pin("gate 0 or 59"),
            state_schema: pin("stateless task with page counter"),
            state_semantics: pin("reset paid reads at new task"),
        },
        training_lineage: None,
        rollback_predecessor: None,
    }
}

fn actors(code: Digest32) -> LearningIterationOwnersV1 {
    LearningIterationOwnersV1 {
        evidence_trust_digest: Digest32::of_parts(&[b"local research operators", code.as_array()]),
        experience: id("local:task"),
        dataset: id("local:dataset"),
        trainer: id("local:fit"),
        evaluator: id("local:paired"),
        proposal: id("local:proposal"),
        selector: id("local:selection"),
        next_use_observer: id("local:readback"),
    }
}

fn request(
    run: &Run,
    parent: &CellCompatibilityBundleV1,
    code: Digest32,
) -> LearningIterationRequestV1 {
    let g = run.generation;
    let protocol = Digest32::of_bytes(&read(&run.code.join("FASHION_PROTOCOL.md")));
    let controller = Digest32::of_bytes(&read(&run.code.join("OBSERVED_PROTOCOL.md")));
    let started = run.observed("opened", now());
    LearningIterationRequestV1 {
        operation_id: id(&format!("fashion:iteration:{g}")),
        principal_id: id("local:research"),
        agent_id: id("local:fashion"),
        cell_id: id("local:view-control"),
        source_run_id: id(&format!("fashion:a:{g}")),
        completed_task_receipt: run.digest("experience.bin"),
        selected_artifact_digest: run.digest("parent.bin"),
        evaluation_profile: protocol,
        selected_bundle: parent.clone(),
        envelope: IterationEnvelopeV1 {
            envelope_id: id(&format!("fashion:window:{g}")),
            base_commit: pin("3191915ac2d68340fedc8fceca6967b22a357547"),
            base_tree: code,
            objective_digest: protocol,
            grammar_digest: controller,
            maximum_files: 1,
            maximum_diff_bytes: 2560,
            maximum_candidates: 1,
            maximum_parallel_sandboxes: 1,
            expiry_unix_seconds: started + 600,
        },
        budget: LearningIterationBudgetV1 {
            maximum_dataset_rows: 2048,
            maximum_dataset_bytes: 81920,
            maximum_training_steps: 2048,
            maximum_training_milliseconds: 120000,
            maximum_artifact_bytes: 2560,
        },
    }
}

fn publish(
    run: &Run,
    c: &mut Coordinator,
    scope: &FrozenLearningScopeV2,
    parent: &CellCompatibilityBundleV1,
    adopt: bool,
) -> (CellCompatibilityBundleV1, (i64, i64)) {
    let g = run.generation;
    let picked = c.next_task_bundle().expect("eligible next task").clone();
    let bundle = picked.digest().expect("selected bundle");
    let selected = if adopt { "candidate.bin" } else { "parent.bin" };
    run.snapshot("selected.bin", &run.read(selected));
    assert_eq!(
        Some(run.digest("selected.bin")),
        picked.components.cell_adapter
    );
    let selection_digest = Digest32::of_parts(&[
        c.snapshot().head_digest.as_array(),
        bundle.as_array(),
        run.digest("selected.bin").as_array(),
    ]);
    run.snapshot("selected.digest", selection_digest.as_array());
    record(
        run,
        c,
        scope,
        Obs::Selection {
            candidate_bundle: bundle,
            selection_digest,
        },
        selection_digest,
    );
    let req = &c.snapshot().request;
    let partition = CellStatePartitionV1 {
        principal_id: req.principal_id.clone(),
        agent_id: req.agent_id.clone(),
        cell_id: req.cell_id.clone(),
        run_id: id(&format!("fashion:next:{g}")),
    };
    let checkpoint = 0_i64.to_le_bytes();
    run.snapshot("next.cursor", &checkpoint);
    let checkpoint_digest = run.digest("next.cursor");
    let operation_id = req.operation_id.clone();
    let owner = id("local:page-owner");
    let plan = adopt.then(|| {
        prepare_cell_bundle_cutover_v1(
            operation_id.clone(),
            owner.clone(),
            partition.clone(),
            parent,
            &picked,
            CellStateTransitionV1::Reset {
                initializer: pin("empty paid-read cursor"),
                target_checkpoint: checkpoint_digest,
            },
        )
        .expect("scoped reset")
    });
    run.port("consume");
    let actual = reduce::words(&run.root.join("selected.bin"));
    let usage = reduce::usage(&run.root, "next.bin", &actual, 52896 + (g - 1) * 3552, 3552);
    assert_eq!(
        Some(run.digest("next.bin.readback")),
        picked.components.cell_adapter
    );
    assert_eq!(run.digest("next.cursor"), checkpoint_digest);
    assert_eq!(run.digest("cursor.readback"), checkpoint_digest);
    let committed_step_receipt = run.digest("next.bin");
    let receipt = Digest32::of_parts(&[
        run.digest("next.bin.readback").as_array(),
        checkpoint_digest.as_array(),
        partition.digest().as_array(),
        committed_step_receipt.as_array(),
    ]);
    run.snapshot("task.publication", receipt.as_array());
    let obs = if let Some(plan) = plan {
        let observed = CellBundleCutoverReceiptV1 {
            operation_id,
            state_owner: owner,
            state_partition_digest: partition.digest(),
            plan_digest: plan.plan_digest(),
            observed_bundle: bundle,
            observed_generation: picked.generation,
            observed_checkpoint: checkpoint_digest,
            owner_receipt_digest: receipt,
        };
        validate_cell_bundle_readback_v1(&plan, &observed).expect("readback");
        Obs::NextUse {
            candidate_bundle: bundle,
            state_partition: partition,
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
            state_cutover_receipt: receipt,
        }
    } else {
        assert_eq!(parent, &picked);
        Obs::RetainedModelNextUse {
            retained_bundle: bundle,
            state_partition: partition,
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
            task_owner_publication: receipt,
        }
    };
    record(run, c, scope, obs, receipt);
    (picked, usage)
}

fn cycle(
    run: &Run,
    parent: &CellCompatibilityBundleV1,
    code: Digest32,
) -> (CellCompatibilityBundleV1, Value) {
    let g = run.generation;
    let old = reduce::words(&run.root.join("parent.bin"));
    assert_eq!(
        Some(run.digest("parent.bin")),
        parent.components.cell_adapter
    );
    run.port("source");
    let first = reduce::usage(
        &run.root,
        "experience.bin",
        &old,
        800 + (g - 1) * 26048,
        2048,
    );
    let req = request(run, parent, code);
    let people = actors(code);
    let rule = Digest32::of_parts(&[code.as_array(), &g.to_le_bytes()]);
    let scope = FrozenLearningScopeV2::freeze(&req, &people, LearningUpdateScopeV2::Cell, rule)
        .expect("fixed cell scope");
    let mut c = Coordinator::new(req.clone(), people)
        .expect("coordinator")
        .with_frozen_scope(scope.clone())
        .expect("cell scope");
    if let Some(split) = &run.split {
        split.enter(&c, &scope);
    }
    let episode = run.digest("experience.bin");
    record(
        run,
        &mut c,
        &scope,
        Obs::Experience {
            episode_digest: episode,
            completed_task_receipt: episode,
        },
        episode,
    );
    run.port("dataset");
    let dataset = run.digest("dataset.bin");
    assert_eq!(run.read("dataset.bin").len(), 81920);
    record(
        run,
        &mut c,
        &scope,
        Obs::Dataset {
            snapshot_digest: dataset,
            episode_digest: episode,
            withdrawal_frontier: pin("fixed public sample ids"),
            rows: 2048,
            bytes: 81920,
        },
        dataset,
    );

    let start = Instant::now();
    run.port("train");
    let millis = run.observed(
        "fit.millis",
        u64::try_from(start.elapsed().as_millis()).expect("duration"),
    );
    let proposed = reduce::words(&run.root.join("candidate.bin"));
    reduce::training(&run.root, g, &proposed);
    let adapter = run.digest("candidate.bin");
    let mut child = parent.clone();
    let previous = parent.digest().expect("previous");
    child.artifact_id = id(&format!("fashion:proposal:{g}"));
    child.generation = parent.generation.next().expect("next generation");
    child.components.cell_adapter = Some(adapter);
    child.training_lineage = Some(CellTrainingLineageV1 {
        source_bundle: previous,
        dataset,
        update_rule: rule,
        evaluation_profile: req.evaluation_profile,
    });
    child.rollback_predecessor = Some(previous);
    let candidate_bundle = child.digest().expect("child");
    record(
        run,
        &mut c,
        &scope,
        Obs::Training {
            candidate: Box::new(child),
            steps: 2048,
            milliseconds: millis,
            artifact_bytes: 2560,
        },
        adapter,
    );

    run.port("evaluate");
    let (decision, purchases) = reduce::evaluation(&run.root, &old, &proposed);
    let frozen: Value =
        serde_json::from_slice(&read(&run.code.join(format!("g{g}.json")))).expect("precommit");
    let expected =
        serde_json::from_value::<Vec<Vec<Vec<i64>>>>(frozen["proposal"].clone()).expect("table");
    assert_eq!(
        proposed,
        expected.into_iter().flatten().flatten().collect::<Vec<_>>()
    );
    let original = &frozen["evaluation"];
    assert_eq!(original["full_reads"], purchases);
    assert_eq!(
        original["outcome"],
        match decision {
            1 => "adopt",
            2 => "reject",
            _ => "hold",
        }
    );
    let adopt = decision == 1;
    let evaluation = Digest32::of_parts(&[
        run.digest("cheap.bin").as_array(),
        run.digest("purchases.bin").as_array(),
        run.digest("verdict.bin").as_array(),
    ]);
    record(
        run,
        &mut c,
        &scope,
        Obs::Evaluation {
            candidate_bundle,
            evaluation_profile: req.evaluation_profile,
            disposition: if adopt {
                LearningEvaluationDispositionV1::Qualified
            } else {
                LearningEvaluationDispositionV1::NoUpdate
            },
        },
        evaluation,
    );
    if adopt {
        let proposal = Digest32::of_parts(&[candidate_bundle.as_array(), evaluation.as_array()]);
        run.snapshot("proposal.digest", proposal.as_array());
        record(
            run,
            &mut c,
            &scope,
            Obs::Proposal {
                candidate_bundle,
                proposal_id: req.operation_id,
                composition_digest: proposal,
                disposition: LearningProposalDispositionV1::UpdateCandidates,
            },
            proposal,
        );
    } else {
        assert_eq!(c.disposition(), LearningIterationDispositionV1::NoUpdate);
        assert!(!run.root.join("proposal.digest").exists());
    }
    let (active, next) = publish(run, &mut c, &scope, parent, adopt);
    assert_eq!(
        c.disposition(),
        LearningIterationDispositionV1::UsedByNextTask
    );
    assert_eq!(c.next_stage(), None);
    assert_eq!(
        frozen["selected_sha256"],
        run.digest("selected.bin").to_string()
    );
    assert_eq!(run.code_pin(), code);
    let result = json!({"learning_cycle":g,"receipts":c.snapshot().receipts.len(),"parent_bundle":previous.to_string(),
        "candidate_bundle":candidate_bundle.to_string(),"adopted":adopt,"next_task_count":3552,
        "active_bundle":active.digest().expect("active").to_string(),
        "selected":run.digest("selected.bin").to_string(),"source_reads":first.0,"source_units":first.1,
        "evaluation_reads":purchases,"next_reads":next.0,"next_units":next.1,"fit_process_ms":millis,
        "next_output":run.digest("next.bin").to_string(),"dataset":dataset.to_string(),
        "head":c.snapshot().head_digest.to_string(),"state":format!("{:?}",c.disposition())});
    run.snapshot(
        "summary.json",
        &serde_json::to_vec(&result).expect("summary"),
    );
    (active, result)
}

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.first().and_then(|arg| arg.to_str()) == Some("handoff") {
        return handoff::run(&args);
    }
    assert_eq!(
        args.len(),
        6,
        "run|replay python code libs data run_directory"
    );
    let replay = match args[0].to_str() {
        Some("run") => false,
        Some("replay") => true,
        _ => panic!("mode"),
    };
    let home = PathBuf::from(&args[5]);
    if !replay {
        std::fs::create_dir(&home).expect("fresh run root");
    }
    let mut run = Run {
        python: args[1].clone().into(),
        code: args[2].clone().into(),
        libs: args[3].clone().into(),
        data: args[4].clone().into(),
        root: home.join("first"),
        generation: 1,
        replay,
        split: None,
    };
    if !replay {
        std::fs::create_dir(&run.root).expect("fresh first");
    }
    let code = run.code_pin();
    let parent = initial(&run, code);
    run.snapshot("parent.bin", &run.read("init.bin"));
    let (active, one) = cycle(&run, &parent, code);
    let prior = run.read("selected.bin");
    run.root = home.join("second");
    run.generation = 2;
    if !replay {
        std::fs::create_dir(&run.root).expect("fresh second");
    }
    run.snapshot("parent.bin", &prior);
    let (_, two) = cycle(&run, &active, code);
    println!(
        "{}",
        json!({"cycles":[one,two],"code":code.to_string(),
                          "research_only":true,"ordinary_daemon":false})
    );
}
