//! Isolated GRID research identities. Never accepts production signing material.
#![forbid(unsafe_code)]
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};
use serde_json::{Value, json};
use std::error::Error;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
use std::path::Path;
use std::time::{SystemTime, UNIX_EPOCH};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Observation = LearningIterationObservationV1;
type Coordinator = LearningIterationCoordinatorV1;
type Bundle = CellCompatibilityBundleV1;
type Stage = LearningIterationStageV1;
type D = Digest32;

const ROLES: [&str; 8] = [
    "request",
    "experience",
    "dataset",
    "training",
    "evaluation",
    "proposal",
    "selection",
    "next",
];
const TRUST: &str = "authority/verifiers.json";
const DOMAIN: &[u8] = b"research:grid:isolated:iteration:v1\0";

fn check(ok: bool, what: &'static str) -> Result<()> {
    if !ok {
        return Err(what.into());
    }
    Ok(())
}

fn read(path: &Path, cap: u64) -> Result<Vec<u8>> {
    let stat = fs::symlink_metadata(path)?;
    check(
        stat.file_type().is_file() && stat.len() <= cap,
        "file bound",
    )?;
    let content = fs::read(path)?;
    check(content.len() as u64 == stat.len(), "read changed")?;
    Ok(content)
}

fn install(path: &Path, body: &[u8]) -> Result<()> {
    let base = path.parent().ok_or("parent")?;
    let temp = path.with_extension(format!("new{}", std::process::id()));
    let mut f = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(&temp)?;
    f.write_all(body)?;
    f.sync_all()?;
    fs::hard_link(&temp, path)?;
    fs::remove_file(temp)?;
    File::open(base)?.sync_all()?;
    check(read(path, 1 << 20)? == body, "install mismatch")
}

fn init() -> Result<()> {
    let dir = Path::new("authority");
    fs::create_dir(dir)?;
    fs::set_permissions(dir, fs::Permissions::from_mode(0o700))?;
    let mut rng = File::open("/dev/urandom")?;
    let mut keys = json!({});
    for role in ROLES {
        let mut seed = [0u8; 32];
        rng.read_exact(&mut seed)?;
        let key = SigningKey::from_bytes(&seed);
        install(&dir.join(format!("{role}.local")), &seed)?;
        keys[role] = json!(key.verifying_key().to_bytes().to_vec());
    }
    let buf = serde_json::to_vec(&keys)?;
    install(Path::new(TRUST), &buf)?;
    println!("{}", D::of_bytes(&buf));
    Ok(())
}

fn role(stage: Stage) -> &'static str {
    match stage {
        Stage::Experience => "experience",
        Stage::Dataset => "dataset",
        Stage::Training => "training",
        Stage::Evaluation => "evaluation",
        Stage::Proposal => "proposal",
        Stage::Selection => "selection",
        Stage::NextUse => "next",
    }
}

fn id(text: &str) -> StableId {
    StableId::new(format!("grid-isolated:{text}")).expect("fixed research label")
}

fn s<'a>(a: &'a Value, k: &str) -> Result<&'a str> {
    a[k].as_str().ok_or_else(|| format!("string {k}").into())
}
fn d(a: &Value, k: &str) -> Result<D> {
    let out: D = s(a, k)?.parse()?;
    check(!out.is_zero(), "zero pin")?;
    Ok(out)
}
fn n(a: &Value, k: &str) -> Result<u64> {
    a[k].as_u64().ok_or_else(|| format!("integer {k}").into())
}
fn now() -> Result<u64> {
    Ok(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())
}

struct Channel<'a> {
    slot: &'a str,
    dir: &'a Path,
    registry: Value,
    audit: bool,
}
impl Channel<'_> {
    fn evidence(&self, role: &str) -> Result<(Value, D)> {
        let buf = read(&self.dir.join(format!("{role}.json")), 1 << 20)?;
        let v: Value = serde_json::from_slice(&buf)?;
        check(
            s(&v, "slot")? == self.slot && s(&v, "stage")? == role,
            "crossed evidence",
        )?;
        Ok((v, D::of_bytes(&buf)))
    }

    fn has(&self, role: &str) -> bool {
        self.dir.join(format!("{role}.seal")).is_file()
    }

    fn seal(&self, role: &str, message: &[u8], issue: bool) -> Result<()> {
        check(ROLES.contains(&role), "invalid role")?;
        let path = self.dir.join(format!("{role}.seal"));
        let bytes: [u8; 32] = serde_json::from_value(self.registry[role].clone())?;
        let vk = VerifyingKey::from_bytes(&bytes)?;
        let data = [DOMAIN, role.as_bytes(), b"\0", message].concat();
        if issue && !path.exists() {
            let f = Path::new("authority").join(format!("{role}.local"));
            check(
                fs::symlink_metadata(&f)?.permissions().mode() & 0o077 == 0,
                "private mode",
            )?;
            let seed: [u8; 32] = read(&f, 32)?.try_into().map_err(|_| "local identity")?;
            let key = SigningKey::from_bytes(&seed);
            check(key.verifying_key() == vk, "wrong local role")?;
            let sig: Signature = key.sign(&data);
            install(&path, &sig.to_bytes())?;
        }
        let sig: [u8; 64] = read(&path, 64)?.try_into().map_err(|_| "seal length")?;
        let sig = Signature::from_bytes(&sig);
        vk.verify_strict(&data, &sig)
            .map_err(|_| "signature mismatch")?;
        if self.audit {
            let mut changed = data;
            changed.push(0u8);
            check(vk.verify_strict(&changed, &sig).is_err(), "altered record")?;
        }
        Ok(())
    }
}

fn components(m: &Value) -> Result<CellBundleComponentsV1> {
    Ok(CellBundleComponentsV1 {
        base: d(m, "base")?,
        encoder: d(m, "encoder")?,
        heads: d(m, "heads")?,
        composition: d(m, "composition")?,
        calibration: d(m, "calibration")?,
        cell_adapter: None,
        organ_adapter: None,
        tokenizer: d(m, "tokenizer")?,
        normalizer: d(m, "normalizer")?,
        numeric_profile: d(m, "numeric_profile")?,
        output_schema: d(m, "output_schema")?,
        state_schema: d(m, "state_schema")?,
        state_semantics: d(m, "state_semantics")?,
    })
}

fn opening(
    channel: &Channel<'_>,
    a: &Value,
    trust: D,
    profile: D,
) -> Result<(Coordinator, FrozenLearningScopeV2)> {
    let name = channel.slot;
    let artifact = d(a, "model")?;
    let selected_bundle = Bundle {
        artifact_id: id(&format!("{name}:parent")),
        generation: Generation::new(1)?,
        components: components(&a["components"])?,
        training_lineage: None,
        rollback_predecessor: None,
    };
    check(
        d(a, "profile")? == profile && d(a, "trust")? == trust,
        "request pins",
    )?;
    let created = n(a, "observed")?;
    check(created > 0 && created <= now()?, "initial time")?;
    let request = LearningIterationRequestV1 {
        operation_id: id(&format!("{name}:update")),
        principal_id: id("study"),
        agent_id: id("readout"),
        cell_id: id(name),
        source_run_id: id("task-A"),
        completed_task_receipt: d(a, "completed")?,
        selected_artifact_digest: artifact,
        evaluation_profile: profile,
        selected_bundle,
        envelope: IterationEnvelopeV1 {
            envelope_id: id(&format!("{name}:window")),
            base_commit: d(a, "commit")?,
            base_tree: d(a, "tree")?,
            objective_digest: profile,
            grammar_digest: d(a, "grammar")?,
            maximum_files: 1,
            maximum_diff_bytes: 1 << 20,
            maximum_candidates: 1,
            maximum_parallel_sandboxes: 1,
            expiry_unix_seconds: created.checked_add(86400).ok_or("deadline")?,
        },
        budget: LearningIterationBudgetV1 {
            maximum_dataset_rows: 8192,
            maximum_dataset_bytes: 128 << 20,
            maximum_training_steps: 1000,
            maximum_training_milliseconds: 300_000,
            maximum_artifact_bytes: 4 << 20,
        },
    };
    let owners = LearningIterationOwnersV1 {
        evidence_trust_digest: trust,
        experience: id("experience"),
        dataset: id("dataset"),
        trainer: id("training"),
        evaluator: id("evaluation"),
        proposal: id("proposal"),
        selector: id("selection"),
        next_use_observer: id("next"),
    };
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        d(a, "rule")?,
    )?;
    let state = Coordinator::new(request, owners)?.with_frozen_scope(scope.clone())?;
    Ok((state, scope))
}

fn partition(state: &Coordinator) -> CellStatePartitionV1 {
    let r = &state.snapshot().request;
    CellStatePartitionV1 {
        principal_id: r.principal_id.clone(),
        agent_id: r.agent_id.clone(),
        cell_id: r.cell_id.clone(),
        run_id: id("task-C"),
    }
}

fn cutover(state: &Coordinator, selection: &Value) -> Result<Option<CellBundleCutoverPlanV1>> {
    let next = state.next_task_bundle().ok_or("no selection")?;
    let a = &state.snapshot().request;
    if next == &a.selected_bundle {
        return Ok(None);
    }
    let plan = prepare_cell_bundle_cutover_v1(
        a.operation_id.clone(),
        id("isolated-state"),
        partition(state),
        &a.selected_bundle,
        next,
        CellStateTransitionV1::Reset {
            initializer: d(selection, "initializer")?,
            target_checkpoint: d(selection, "checkpoint")?,
        },
    )?;
    Ok(Some(plan))
}

fn decision(slot: &str, v: &Value) -> Result<bool> {
    let mut pass = true;
    let keys: &[&str] = if slot.ends_with('W') {
        &["W_B", "W_S"]
    } else {
        &["S_B"]
    };
    for k in keys {
        let x = v["tests"][*k].as_f64().ok_or("missing endpoint")?;
        pass &= x.is_finite() && x > 0.;
    }
    check(v["accepted"].as_bool() == Some(pass), "disposition")?;
    Ok(pass)
}

fn observe(
    ch: &Channel<'_>,
    state: &Coordinator,
    stage: Stage,
    v: &Value,
    h: D,
) -> Result<Observation> {
    let request = &state.snapshot().request;
    let parent = &request.selected_bundle;
    let first = parent.digest()?;
    let candidate = || -> Result<D> { Ok(state.candidate().ok_or("no candidate")?.digest()?) };
    let seen = |role| -> Result<D> { Ok(ch.evidence(role)?.1) };
    let chosen =
        || -> Result<D> { Ok(state.next_task_bundle().ok_or("choice pending")?.digest()?) };
    let result = match stage {
        Stage::Experience => {
            check(
                d(v, "completed")? == request.completed_task_receipt,
                "origin",
            )?;
            Observation::Experience {
                episode_digest: h,
                completed_task_receipt: d(v, "completed")?,
            }
        }
        Stage::Dataset => Observation::Dataset {
            snapshot_digest: d(v, "snapshot")?,
            episode_digest: d(v, "experience")?,
            withdrawal_frontier: d(v, "frontier")?,
            rows: n(v, "rows")?.try_into()?,
            bytes: n(v, "bytes")?,
        },
        Stage::Training => {
            let comp = components(&v["components"])?;
            check(
                d(v, "source")? == request.selected_artifact_digest
                    && d(v, "model")? != request.selected_artifact_digest
                    && comp.heads != parent.components.heads
                    && comp.calibration == parent.components.calibration,
                "trained weights",
            )?;
            let item = Bundle {
                artifact_id: id(&format!("{}:trained", ch.slot)),
                generation: parent.generation.next()?,
                components: comp,
                training_lineage: Some(CellTrainingLineageV1 {
                    source_bundle: first,
                    dataset: d(v, "snapshot")?,
                    update_rule: d(v, "rule")?,
                    evaluation_profile: d(v, "profile")?,
                }),
                rollback_predecessor: Some(first),
            };
            Observation::Training {
                candidate: Box::new(item),
                steps: n(v, "steps")?,
                milliseconds: n(v, "milliseconds")?,
                artifact_bytes: n(v, "bytes")?,
            }
        }
        Stage::Evaluation => {
            check(
                d(v, "training")? == seen("training")?
                    && d(v, "candidate")? == candidate()?
                    && d(v, "results")? != D::ZERO,
                "evaluation inputs",
            )?;
            let disposition = if decision(ch.slot, v)? {
                LearningEvaluationDispositionV1::Qualified
            } else {
                LearningEvaluationDispositionV1::NoUpdate
            };
            Observation::Evaluation {
                candidate_bundle: candidate()?,
                evaluation_profile: d(v, "profile")?,
                disposition,
            }
        }
        Stage::Proposal => {
            check(
                d(v, "candidate")? == candidate()? && d(v, "evaluation")? == seen("evaluation")?,
                "proposal lineage",
            )?;
            let composition = state
                .candidate()
                .ok_or("proposal candidate")?
                .components
                .composition;
            check(composition == d(v, "composition")?, "composition")?;
            Observation::Proposal {
                candidate_bundle: candidate()?,
                proposal_id: request.operation_id.clone(),
                composition_digest: composition,
                disposition: LearningProposalDispositionV1::UpdateCandidates,
            }
        }
        Stage::Selection => {
            let proposed = chosen()? != first;
            let model = if proposed {
                d(&ch.evidence("training")?.0, "model")?
            } else {
                request.selected_artifact_digest
            };
            check(
                d(v, "bundle")? == chosen()?
                    && d(v, "model")? == model
                    && d(v, "evaluation")? == seen("evaluation")?
                    && v["adopt"].as_bool() == Some(proposed),
                "choice inconsistent",
            )?;
            if proposed {
                check(d(v, "proposal")? == seen("proposal")?, "proposal pin")?;
            } else {
                check(v["proposal"].is_null(), "retained proposal")?;
            }
            let _ = d(v, "checkpoint")?;
            let _ = cutover(state, v)?;
            Observation::Selection {
                candidate_bundle: chosen()?,
                selection_digest: h,
            }
        }
        Stage::NextUse => {
            let (selection, selected) = ch.evidence("selection")?;
            let checkpoint = d(v, "checkpoint")?;
            let step = d(v, "committed")?;
            let owner = d(v, "publication")?;
            check(
                d(v, "selection")? == selected
                    && d(v, "model")? == d(&selection, "model")?
                    && d(v, "bundle")? == chosen()?
                    && checkpoint == d(&selection, "checkpoint")?
                    && s(v, "run")? == "task-C"
                    && step != request.completed_task_receipt
                    && n(v, "delivered")? > 0
                    && n(v, "files")? == n(v, "delivered")?.checked_mul(4).ok_or("files")?,
                "consumption identity",
            )?;
            if let Some(plan) = cutover(state, &selection)? {
                let receipt = CellBundleCutoverReceiptV1 {
                    operation_id: request.operation_id.clone(),
                    state_owner: id("isolated-state"),
                    state_partition_digest: d(v, "partition")?,
                    plan_digest: d(v, "plan")?,
                    observed_bundle: d(v, "bundle")?,
                    observed_generation: Generation::new(n(v, "generation")?)?,
                    observed_checkpoint: checkpoint,
                    owner_receipt_digest: owner,
                };
                validate_cell_bundle_readback_v1(&plan, &receipt)?;
                Observation::NextUse {
                    candidate_bundle: chosen()?,
                    state_partition: partition(state),
                    checkpoint_digest: checkpoint,
                    selection_digest: selected,
                    committed_step_receipt: step,
                    state_cutover_receipt: owner,
                }
            } else {
                check(
                    v["plan"].is_null()
                        && n(v, "generation")? == 1
                        && d(v, "partition")? == partition(state).digest(),
                    "retention",
                )?;
                Observation::RetainedModelNextUse {
                    retained_bundle: first,
                    state_partition: partition(state),
                    checkpoint_digest: checkpoint,
                    selection_digest: selected,
                    committed_step_receipt: step,
                    task_owner_publication: owner,
                }
            }
        }
    };
    Ok(result)
}

fn probe(state: &Coordinator, receipt: &LearningIterationReceiptV1, when: u64) -> Result<usize> {
    let mut checks = 0;
    for i in 0..6 {
        let mut altered = receipt.clone();
        match i {
            0 => altered.actor_id = id("invalid"),
            1 => altered.predecessor = D::ZERO,
            2 => altered.operation_id = id("other-operation"),
            3 => altered.evidence_digest = D::ZERO,
            4 => altered.observed_unix_seconds = 0,
            _ => match &mut altered.observation {
                Observation::Experience {
                    completed_task_receipt,
                    ..
                } => *completed_task_receipt = D::ZERO,
                Observation::Dataset { rows, .. } => *rows = u32::MAX,
                Observation::Training { candidate, .. } => {
                    candidate.components.base = D::of_bytes(b"other base")
                }
                Observation::Evaluation {
                    evaluation_profile, ..
                } => *evaluation_profile = D::ZERO,
                Observation::Proposal {
                    candidate_bundle, ..
                }
                | Observation::Selection {
                    candidate_bundle, ..
                } => *candidate_bundle = D::ZERO,
                Observation::NextUse {
                    state_partition, ..
                }
                | Observation::RetainedModelNextUse {
                    state_partition, ..
                } => {
                    state_partition.run_id = state.snapshot().request.source_run_id.clone();
                }
            },
        }
        let mut scratch = state.clone();
        check(
            scratch.record(altered, when).is_err() && scratch.snapshot() == state.snapshot(),
            "negative control",
        )?;
        checks += 1;
    }
    Ok(checks)
}

fn run(slot: &str, trust: D, profile: D, action: &str) -> Result<()> {
    check(
        matches!(
            slot,
            "17HS_S" | "17HS_W" | "71HS_S" | "71HS_W" | "131HS_S" | "131HS_W"
        ),
        "slot",
    )?;
    let dir = Path::new("slots").join(slot);
    let registry = read(Path::new(TRUST), 16384)?;
    check(D::of_bytes(&registry) == trust, "unexpected local trust")?;
    let ch = Channel {
        slot,
        dir: &dir,
        registry: serde_json::from_slice(&registry)?,
        audit: action == "audit",
    };
    let (request, hash) = ch.evidence("request")?;
    let (mut state, scope) = opening(&ch, &request, trust, profile)?;
    let initial = state.snapshot().head_digest;
    let binding = scope.binding();
    let root = [
        hash.as_array().as_slice(),
        initial.as_array(),
        binding.as_array(),
    ]
    .concat();
    ch.seal("request", &root, action == "request")?;
    let mut stages = vec!["request"];
    let mut negative = 0;
    let mut replays = 0;
    let mut prev = n(&request, "observed")?;
    while let Some(stage) = state.next_stage() {
        let key = role(stage);
        let issue = key == action && !ch.has(key);
        if !issue && !ch.has(key) {
            break;
        }
        let (v, hash) = ch.evidence(key)?;
        let head = state.snapshot().head_digest;
        let t = n(&v, "observed")?;
        check(
            t >= prev && t <= now()? && d(&v, "previous")? == head,
            "stage binding",
        )?;
        let receipt = LearningIterationReceiptV1 {
            operation_id: state.snapshot().request.operation_id.clone(),
            predecessor: head,
            actor_id: state.snapshot().owners.owner(stage).clone(),
            evidence_digest: hash,
            observed_unix_seconds: t,
            observation: observe(&ch, &state, stage, &v, hash)?,
        };
        let payload = learning_iteration_receipt_signing_bytes_v1(&receipt)?;
        if ch.audit {
            negative += probe(&state, &receipt, t)?;
        }
        let result = state.record(receipt.clone(), if issue { now()? } else { t })?;
        check(result == D::of_bytes(&payload), "receipt identity")?;
        ch.seal(key, &payload, issue)?;
        if ch.audit {
            let saved = state.snapshot().clone();
            check(
                state.record(receipt, u64::MAX)? == result && *state.snapshot() == saved,
                "exact replay",
            )?;
            replays += 1;
        }
        state = Coordinator::from_snapshot(state.snapshot().clone())?
            .with_frozen_scope(scope.clone())?;
        stages.push(key);
        prev = t;
    }
    check(
        matches!(action, "inspect" | "audit") || stages.contains(&action),
        "not the expected stage",
    )?;
    for key in ROLES {
        check(stages.contains(&key) == ch.has(key), "unreachable receipt")?;
    }
    let selected = stages.contains(&"selection");
    let plan = if selected {
        cutover(&state, &ch.evidence("selection")?.0)?.map(|p| p.plan_digest().to_string())
    } else {
        None
    };
    let bundle = |b: &Bundle| b.digest().map(|d| d.to_string());
    let report = json!({
        "slot":slot,"initial":initial.to_string(),"scope":binding.to_string(),
        "head":state.snapshot().head_digest.to_string(),
        "parent":bundle(&state.snapshot().request.selected_bundle)?,
        "candidate":state.candidate().map(bundle).transpose()?,
        "chosen":state.next_task_bundle().map(bundle).transpose()?,
        "partition":partition(&state).digest().to_string(),"plan":plan,
        "disposition":format!("{:?}",state.disposition()),
        "awaiting":state.next_stage().map(role),"stages":stages,
        "negative":negative,"replays":replays,
    });
    println!("{report}");
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    match args.as_slice() {
        [op] if op == "init" => init(),
        [op, slot, trust, profile] => run(slot, trust.parse()?, profile.parse()?, op),
        _ => Err("expected an isolated study command".into()),
    }
}
