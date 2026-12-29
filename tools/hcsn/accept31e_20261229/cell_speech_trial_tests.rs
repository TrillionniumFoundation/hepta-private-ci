//! Trial-only restart guest. These tests do not expose a production selector.
use super::*;
use codex_hepta_types::{
    CellRoleStateTransformKindV1, CellRoleStateTransformV1, CellRoleTransitionModeV1,
    CellRoleTransitionV1,
};
use pretty_assertions::assert_eq;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::Command;

fn version(
    bank: &[u8],
    source: &[u8],
    generation: u64,
    ancestor: Digest32,
) -> (guard::Definition, ReaderPort) {
    let physical_digest = Digest32::from_array(checked(source.try_into()));
    let mut identity = b"spoken.v1.projection.q20.centroids6.margin8.dt91.dt135".to_vec();
    identity.extend_from_slice(source);
    identity.extend_from_slice(Digest32::of_bytes(bank).as_array());
    let mut base = definition_event();
    let g = checked(Generation::new(generation));
    base.runtime.generation = g;
    base.runtime.calibration.generation = g;
    base.native.generation = g;
    base.bundle_digest = Digest32::of_bytes(&identity);
    base.state_schema_digest = d("HCSN.dual.clock.eleven.width.eight.words.q30");
    base.max_input_bytes = 1024;
    base.max_resident_bytes = 1 << 20;
    base.native.model_digest = Digest32::of_bytes(bank);
    base.native.width = WIDTH;
    base.native.normalization_digest = d("two.dct8.unit.q20.shifted");
    base.runtime.model_manifest_digest = base.bundle_digest;
    base.runtime.weights_digest = physical_digest;
    base.runtime.head_digest = base.native.model_digest;
    base.runtime.native_config_digest = checked(base.native.digest());
    base.runtime.encoder_digest = d("perception.dct8x16.x2.leu32.q20");
    base.runtime.normalization_digest = base.native.normalization_digest;
    base.runtime.input_feature_dimension = INPUT;
    base.runtime.state_width = WIDTH;
    base.runtime.resource_envelope.p95_latency_micros = 250_000;
    base.runtime.resource_envelope.p99_latency_micros = 1_000_000;
    base.candidates = (0..WIDTH)
        .map(|j| CellCandidateV1 {
            candidate_id: if j == 10 {
                id("abstain")
            } else {
                id(&format!("digit-{j}"))
            },
            activation_index: j,
            kind: if j == 10 {
                CellCandidateKindV1::Abstain
            } else {
                CellCandidateKindV1::Action
            },
        })
        .collect();
    let model = ReaderPort {
        rows: Vec::new(),
        head: bank
            .chunks_exact(8)
            .map(|b| i64::from_le_bytes(checked(b.try_into())))
            .collect(),
        cfg: base.runtime.clone(),
        last: [0; WIDTH],
        micros: Vec::with_capacity(FRAMES),
    };
    let (mut role, profile) =
        super::super::super::super::roles::describe(&base, CellRoleV1::Representation);
    role.capability_profile.update_mode = CellUpdateModeV1::InferenceOnly;
    if generation == 2 {
        let mut lineage = b"hcsn.speech.trial.parent.v1".to_vec();
        lineage.extend_from_slice(ancestor.as_array());
        lineage.extend_from_slice(base.bundle_digest.as_array());
        role.lineage_digest = Digest32::of_bytes(&lineage);
    }
    let cfg = checked(base.bind_role(CellFamilyV1::Perception, &scope("run1"), role, profile));

    (cfg, model)
}

fn transition(parent: &guard::Definition, child: &guard::Definition) -> Digest32 {
    let a = parent.native.role();
    let b = child.native.role();
    assert_eq!(a.generation.get(), 1);
    assert_eq!(b.generation.get(), 2);
    assert_ne!(parent.bundle_digest, child.bundle_digest);
    assert_ne!(parent.runtime.head_digest, child.runtime.head_digest);
    assert_ne!(a.lineage_digest, b.lineage_digest);
    assert_eq!(parent.runtime.weights_digest, child.runtime.weights_digest);
    assert_eq!(a.evidence_owner, id("observer"));
    assert_eq!(b.evidence_owner, id("observer"));
    assert_eq!(a.owner_module, id("proposal"));
    assert_eq!(b.owner_module, id("proposal"));
    assert_eq!(a.port_abi_digest, b.port_abi_digest);
    assert_eq!(
        a.capability_profile.evaluation_profile_digest,
        b.capability_profile.evaluation_profile_digest
    );
    let mut compatibility = b"trial.compatibility.v1".to_vec();
    for name in [
        a.capability_profile.input_port_digest,
        a.capability_profile.output_port_digest,
        a.capability_profile.termination_port_digest,
        a.port_abi_digest,
        parent.runtime.encoder_digest,
    ] {
        compatibility.extend_from_slice(name.as_array());
    }
    assert_eq!(
        a.capability_profile.input_port_digest,
        b.capability_profile.input_port_digest
    );
    assert_eq!(
        a.capability_profile.output_port_digest,
        b.capability_profile.output_port_digest
    );
    assert_eq!(
        a.capability_profile.termination_port_digest,
        b.capability_profile.termination_port_digest
    );
    assert_eq!(parent.runtime.encoder_digest, child.runtime.encoder_digest);
    let plan = CellRoleTransitionV1 {
        transition_id: id("representation-trial-1-2"),
        parent_role: a.role,
        child_role: b.role,
        mode: CellRoleTransitionModeV1::SameRole,
        parent_definition_digest: checked(a.content_digest()),
        child_definition_digest: checked(b.content_digest()),
        compatibility_digest: Digest32::of_bytes(&compatibility),
        state_transform: CellRoleStateTransformV1 {
            kind: CellRoleStateTransformKindV1::Reset,
            source_state_schema_digest: parent.state_schema_digest,
            destination_state_schema_digest: child.state_schema_digest,
            transform_digest: d("trial.new-journal-reset.v1"),
            precondition_digest: checked(parent.semantic_digest()),
            loss_budget_ppm: 1_000_000,
        },
        port_abi_digest: b.port_abi_digest,
        evaluation_profile_digest: b.capability_profile.evaluation_profile_digest,
        lineage_digest: b.lineage_digest,
        authority: AuthorityPosture::DENY_ALL,
    };
    checked(plan.content_digest())
}

fn state_dir(root: &Path, g: u64) -> PathBuf {
    root.join(format!("g{g}"))
}

fn open_journal(
    root: &Path,
    cfg: &guard::Definition,
    create: bool,
) -> Result<JournalOwner, CellExecutionError> {
    let dir = state_dir(root, cfg.runtime.generation.get());
    let file = |name: &str| {
        let mut opt = fs::OpenOptions::new();
        opt.read(true).write(true);
        if create {
            opt.create_new(true);
        }
        checked(opt.open(dir.join(name)))
    };
    let witness = checked(FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope {
            scope_digest: d("cell-owner-journal"),
            objective_digest: d("journal-owner"),
        },
        cfg.runtime.generation,
        64,
    ));
    CellOwnerJournalV1::open(
        file("journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: cfg.clone(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        64,
    )
}

fn put_new(path: &Path, contents: &[u8]) {
    let mut f = checked(
        fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path),
    );
    checked(f.write_all(contents));
    checked(f.sync_all());
}

fn init(root: &Path, dir: &Path, tag: &str) {
    let parent = checked(fs::read(dir.join("head.bin")));
    let stream = checked(fs::read(dir.join("stream.bin")));
    let digest = Digest32::from_array(checked(
        checked(fs::read(dir.join("packet.digest"))).try_into(),
    ));
    let feature: Vec<u8> = parent[2048..4096]
        .chunks_exact(8)
        .flat_map(|word| {
            let sum = i64::from_le_bytes(checked(word.try_into()));
            (((sum + 3) / 6) as u32).to_le_bytes()
        })
        .collect();
    let child = probe(tag, "candidate", dir, &parent, &stream, digest, &feature)
        .unwrap_or_else(|| panic!("missing detached proposal"));
    let (a, _) = version(&parent, &stream, 1, Digest32::ZERO);
    let (b, _) = version(&child, &stream, 2, a.bundle_digest);
    let gate = transition(&a, &b);
    put_new(&root.join("stream.bin"), &stream);
    for (cfg, contents) in [(&a, &parent), (&b, &child)] {
        let g = cfg.runtime.generation.get();
        let path = state_dir(root, g);
        checked(fs::create_dir(&path));
        put_new(&path.join("head.bin"), contents);
        assert_eq!(
            cfg.runtime.head_digest,
            Digest32::of_bytes(&checked(fs::read(path.join("head.bin"))))
        );
        let owner = checked(open_journal(root, cfg, true));
        assert!(checked(owner.snapshot(&scope("run1"))).checkpoint.is_none());
        drop(owner);
        checked(checked(fs::File::open(&path)).sync_all());
        checked(writeln!(
            std::io::stdout().lock(),
            "TRIAL_VERSION,{g},{},{},{},{},{},observer,DENY_ALL",
            cfg.runtime.head_digest,
            cfg.runtime.weights_digest,
            cfg.bundle_digest,
            checked(cfg.semantic_digest()),
            gate
        ));
    }
    checked(checked(fs::File::open(root)).sync_all());
}

fn request_for(k: usize, obs: &[u8]) -> CellStepInputV1 {
    let now = (k + 1) as u64 * 2_000_000;
    let mut input = request(&format!("obs-{k}"), now, 0);
    input.deadline_micros = now + 1_000_000;
    input.observation = obs[k * 1024..k * 1024 + 1024].to_vec();
    input.candidates = (0..WIDTH)
        .map(|j| CellCandidateMaskV1 {
            candidate_id: if j == 10 {
                id("abstain")
            } else {
                id(&format!("digit-{j}"))
            },
            allowed: true,
        })
        .collect();
    input
}

fn run(root: &Path, dir: &Path, action: &str) {
    let env = |name: &str| checked(std::env::var(name));
    let g = checked(env("TRIAL_GENERATION").parse::<u64>());
    let k = checked(env("TRIAL_FEATURE").parse::<usize>());
    assert!(matches!(g, 1 | 2) && k < 2);
    let selected = state_dir(root, g);
    let active = checked(fs::read(selected.join("head.bin")));
    let stream = checked(fs::read(root.join("stream.bin")));
    assert_eq!(Digest32::of_bytes(&active).to_string(), env("TRIAL_HEAD"));
    let ancestor: Digest32 = checked(env("TRIAL_PARENT").parse());
    let (cfg, mut model) = version(&active, &stream, g, ancestor);
    assert_eq!(cfg.runtime.generation.get(), g);
    assert_eq!(cfg.runtime.calibration.generation, cfg.runtime.generation);
    assert_eq!(cfg.bundle_digest.to_string(), env("TRIAL_BUNDLE"));
    assert_eq!(
        checked(cfg.semantic_digest()).to_string(),
        env("TRIAL_DEFINITION")
    );
    assert_eq!(cfg.native.role().generation, cfg.runtime.generation);
    assert_eq!(cfg.native.role().evidence_owner, id("observer"));
    assert_eq!(
        cfg.native.role().capability_profile.update_mode,
        CellUpdateModeV1::InferenceOnly
    );
    if action == "damaged_log" {
        assert!(open_journal(root, &cfg, false).is_err());
        assert!(model.rows.is_empty());
        checked(writeln!(std::io::stdout().lock(), "TRIAL_REJECT,journal,0"));
        return;
    }
    let mut owner = checked(open_journal(root, &cfg, false));
    let prior = checked(owner.snapshot(&scope("run1")));
    let seq = prior
        .checkpoint
        .as_ref()
        .map_or(0, CellCheckpointV1::sequence);
    let obs = checked(fs::read(dir.join("inputs.bin")));
    assert_eq!(Digest32::of_bytes(&obs).to_string(), env("TRIAL_INPUTS"));
    let step = request_for(k, &obs);
    let now = step.monotonic_micros;
    let encoder = CellRoleEncoderV1(&SpeechEncoder);
    let replay = action == "replay";
    let result = if replay {
        assert_eq!(seq, k as u64 + 1);
        let CellStepEntryV1::Replayed(r) =
            checked(enter_cell_step(&cfg, &owner, &encoder, step.clone(), now))
        else {
            panic!("operation did not replay")
        };
        assert!(model.rows.is_empty());
        *r
    } else {
        assert!(matches!(action, "commit" | "commit_lost"));
        assert_eq!(seq, k as u64);
        let receipt = commit(&mut owner, &cfg, &encoder, &mut model, step.clone());
        assert_eq!(model.rows.len(), 1);
        assert!(receipt.representation.drive_q24.as_slice() == model.last.as_slice());
        receipt
    };
    assert!(!result.deadline_exceeded);
    assert_eq!(result.bundle_digest, cfg.bundle_digest);
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    let after = checked(owner.snapshot(&scope("run1")));
    let state = after
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("lost state"));
    assert_eq!(state.sequence(), k as u64 + 1);
    assert_eq!(state.digest(), result.checkpoint_after);
    assert!(checked(owner.pending_inference(&scope("run1"))).is_none());
    let subject =
        checked(cfg.role_evidence_digest(&owner, &step, Digest32::of_bytes(&step.observation)));
    assert!(!subject.is_zero());
    if replay {
        assert!(after == prior);
    }
    if action == "commit_lost" {
        // No successful response or destructor after a durable commit.
        std::process::exit(78);
    }
    // Read an independent copy of the other generation only after the real
    // committed readout. Replay never calls the inference port again.
    let alternate = checked(fs::read(state_dir(root, 3 - g).join("head.bin")));
    let other: Vec<i64> = alternate
        .chunks_exact(8)
        .map(|v| i64::from_le_bytes(checked(v.try_into())))
        .collect();
    let feature: Vec<i64> = step
        .observation
        .chunks_exact(4)
        .map(|x| (i64::from(u32::from_le_bytes(checked(x.try_into()))) - U) * 16)
        .collect();
    let actual = checked(distances(&feature, &model.head));
    let baseline = checked(distances(&feature, &other));
    if !replay {
        assert!(actual == model.rows[0]);
    }
    assert!(actual[0] != baseline[0] && actual[1..] == baseline[1..]);
    assert!(result.representation.drive_q24.as_slice() == margins(actual).as_slice());
    checked(writeln!(
        std::io::stdout().lock(),
        "TRIAL_STEP,{action},{g},{seq},{},{},{},{},{},1,39,DENY_ALL",
        state.sequence(),
        model.rows.len(),
        Digest32::of_bytes(&active),
        cfg.bundle_digest,
        after.definition_digest
    ));
}

#[test]
fn recoverable_generation_trial() {
    if let Ok(action) = std::env::var("TRIAL_GUEST_ACTION") {
        let root = PathBuf::from(checked(std::env::var("TRIAL_PRIVATE")));
        let tag = checked(std::env::var("TRIAL_TAG"));
        assert!(matches!(tag.as_str(), "0.1B" | "0.5B" | "1B"));
        let dir = PathBuf::from(checked(std::env::var("HCSN_PRIVATE_SPOKEN"))).join(&tag);
        if action == "init" {
            init(&root, &dir, &tag);
        } else {
            run(&root, &dir, &action);
        }
        return;
    }
    let script = Path::new(env!("CARGO_MANIFEST_DIR")).join("src/trial_owner.py");
    let status = checked(
        Command::new("/usr/bin/python3")
            .args(["-I", "-B", "-S"])
            .arg(script)
            .arg(checked(std::env::current_exe()))
            .arg(checked(std::env::var("HCSN_TRIAL_ROOT")))
            .status(),
    );
    assert!(status.success());
}
