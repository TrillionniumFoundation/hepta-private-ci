//! Research only. A durable source authorizes replay solely in a private child partition.
//! No control may inject, relabel, or publish the parent checkpoint.
use super::*;
use pretty_assertions::assert_eq;

type Config = guard::Definition;
type Point = <guard::Bound as CellKernelV1>::Checkpoint;
type Observation = CellHistoricalCheckpointV1<guard::Bound>;
type Query = CellHistoricalCheckpointQueryV1;
type Version = (Config, ReaderPort);
type Locks = (
    &'static str,
    &'static str,
    &'static str,
    &'static str,
    &'static str,
);
const PINS: [Locks; 3] = [
    (
        "0.1B",
        "1c22b68fafb54c73b3cc0fdf601a87c3edacaab01f77558695f1429880d0827a",
        "0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635",
        "4ecff14c8b540a615221569536657846fcef5508fc23c139e4f77ca83c861e8f",
        "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
    ),
    (
        "0.5B",
        "85ecd856381a4bb399895ecc098e7938f070325c49a1616c04ad0708535923c8",
        "85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612",
        "029a821e9e9ecdd12e7d6db49921ebd7bb4aa2fc73d38487ba48857199d47484",
        "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
    ),
    (
        "1B",
        "0d3cad835fac4f2bc777fd1c4e71fa9f03dadb36fdb1d14e65f0cf95de244bd2",
        "d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23",
        "3707a380a3740bebed9c36c8143c360d20e69769eec386f9b52cb3d262305d0d",
        "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
    ),
];

fn migration(
    parent: &guard::Definition,
    child: &guard::Definition,
    precondition: Digest32,
) -> Digest32 {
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
        transition_id: id("representation-history-1-2"),
        parent_role: a.role,
        child_role: b.role,
        mode: CellRoleTransitionModeV1::SameRole,
        parent_definition_digest: checked(a.content_digest()),
        child_definition_digest: checked(b.content_digest()),
        compatibility_digest: Digest32::of_bytes(&compatibility),
        state_transform: CellRoleStateTransformV1 {
            kind: CellRoleStateTransformKindV1::Custom,
            source_state_schema_digest: parent.state_schema_digest,
            destination_state_schema_digest: child.state_schema_digest,
            transform_digest: d("replay.observations.exact.q30.fresh.history.v1"),
            precondition_digest: precondition,
            loss_budget_ppm: 0,
        },
        port_abi_digest: b.port_abi_digest,
        evaluation_profile_digest: b.capability_profile.evaluation_profile_digest,
        lineage_digest: b.lineage_digest,
        authority: AuthorityPosture::DENY_ALL,
    };
    checked(plan.content_digest())
}

fn read_pair(pins: Locks) -> (Vec<u8>, Version, Version) {
    let (tag, inputs, parent, child, stream) = pins;
    let path = |name| PathBuf::from(checked(std::env::var(name))).join(tag);
    let obs = checked(fs::read(path("HCSN_PRIVATE_SPOKEN").join("inputs.bin")));
    let folder = path("HCSN_HISTORY_SOURCE");
    let a = checked(fs::read(folder.join("g1/head.bin")));
    let b = checked(fs::read(folder.join("g2/head.bin")));
    let s = checked(fs::read(folder.join("stream.bin")));
    assert_eq!(Digest32::of_bytes(&obs).to_string(), inputs);
    assert_eq!(Digest32::of_bytes(&a).to_string(), parent);
    assert_eq!(Digest32::of_bytes(&b).to_string(), child);
    assert_eq!(
        Digest32::from_array(checked(s.as_slice().try_into())).to_string(),
        stream
    );
    assert!(a.len() == BANK_SIZE && b.len() == BANK_SIZE && a[2048..] == b[2048..]);
    let x = version(&a, &s, 1, Digest32::ZERO);
    let y = version(&b, &s, 2, x.0.bundle_digest);
    assert!(obs.len() == 360 * 4096);
    (obs, x, y)
}

fn open_new(path: &Path, cfg: &Config) -> JournalOwner {
    checked(fs::create_dir_all(state_dir(
        path,
        cfg.runtime.generation.get(),
    )));
    checked(open_journal(path, cfg, true))
}

fn snapshot(owner: &JournalOwner) -> CellOwnerSnapshotV1<guard::Bound> {
    checked(owner.snapshot(&scope("run1")))
}

fn point(item: &Observation) -> &Point {
    checked(
        item.partition_snapshot
            .checkpoint
            .as_ref()
            .ok_or("no checkpoint"),
    )
}

fn capture(
    owner: &JournalOwner,
    result: CellDecisionReceiptV1,
    cfg: &Config,
    step: &CellStepInputV1,
) -> Observation {
    let current = checked(owner.witnessed_checkpoint(
        &result.scope,
        &result.operation_id,
        result.semantic_request_digest,
    ));
    let obs = Observation {
        commit_frame_anchor: current.shared_frame_anchor,
        partition_snapshot: current.partition_snapshot,
        receipt: current.receipt,
    };
    let s = &obs.partition_snapshot;
    let r = &obs.receipt;
    let cp = point(&obs);
    assert!(*r == result && !r.deadline_exceeded && r.authority == AuthorityPosture::DENY_ALL);
    assert!(
        r.operation_id == step.operation_id
            && r.scope == step.scope
            && r.source_frontier == step.source_frontier
    );
    assert!(r.semantic_request_digest == checked(canonical_cell_step_request_digest_v1(cfg, step)));
    assert!(r.bundle_digest == cfg.bundle_digest && r.checkpoint_after == cp.digest());
    assert!(s.scope == step.scope && s.definition_digest == checked(cfg.semantic_digest()));
    assert!(
        s.source_frontier == d("frontier") && s.writer_epoch == 1 && s.revision == cp.sequence()
    );
    assert!(
        !checked(cfg.role_evidence_digest(owner, step, Digest32::of_bytes(&step.observation)))
            .is_zero()
    );
    assert!(checked(owner.pending_inference(&step.scope)).is_none());
    obs
}

fn dispatch(owner: &mut JournalOwner, pair: &mut Version, step: &CellStepInputV1) -> Observation {
    let (cfg, model) = pair;
    let before = snapshot(owner);
    let n = model.rows.len();
    let receipt = commit(
        owner,
        cfg,
        &CellRoleEncoderV1(&SpeechEncoder),
        model,
        step.clone(),
    );
    assert!(
        model.rows.len() == n + 1
            && model.last.as_slice() == receipt.representation.drive_q24.as_slice()
    );
    assert!(
        receipt.checkpoint_before
            == before
                .checkpoint
                .as_ref()
                .map_or(Digest32::ZERO, CellCheckpointV1::digest)
    );
    capture(owner, receipt, cfg, step)
}

fn retry(owner: &JournalOwner, pair: &Version, step: &CellStepInputV1) -> Observation {
    let before = snapshot(owner);
    let CellStepEntryV1::Replayed(r) = checked(enter_cell_step(
        &pair.0,
        owner,
        &CellRoleEncoderV1(&SpeechEncoder),
        step.clone(),
        step.monotonic_micros,
    )) else {
        panic!("not durable")
    };
    let obs = capture(owner, *r, &pair.0, step);
    assert!(before == snapshot(owner));
    obs
}

fn equivalent(a: &Observation, b: &Observation) {
    let (x, y) = (&a.receipt, &b.receipt);
    assert!(a.partition_snapshot == b.partition_snapshot && point(a) == point(b));
    assert!(
        x.operation_digest == y.operation_digest
            && x.semantic_request_digest == y.semantic_request_digest
    );
    assert!(x.checkpoint_before == y.checkpoint_before && x.checkpoint_after == y.checkpoint_after);
    assert!(x.representation == y.representation && x.selected_candidate == y.selected_candidate);
    assert!(x.policy == y.policy && x.confidence_ppm == y.confidence_ppm && x.ood_ppm == y.ood_ppm);
}

fn key(obs: &Observation) -> Query {
    Query {
        commit_frame_anchor: obs.commit_frame_anchor,
        scope: obs.receipt.scope.clone(),
        operation_id: obs.receipt.operation_id.clone(),
        semantic_request_digest: obs.receipt.semantic_request_digest,
    }
}

#[derive(Clone)]
struct Allow {
    old: Digest32,
    new: Digest32,
    source: Digest32,
    writer_epoch: u64,
    scope: CellScopeV1,
    observer: StableId,
    old_generation: u64,
    new_generation: u64,
    old_head: Digest32,
    new_head: Digest32,
    physical: Digest32,
    queries: Vec<Query>,
    issue: Digest32,
}

fn seal(p: &Config, c: &Config, original: &[Observation]) -> Allow {
    assert!(original.len() == 3);
    Allow {
        old: checked(p.semantic_digest()),
        new: checked(c.semantic_digest()),
        source: d("frontier"),
        writer_epoch: 1,
        scope: scope("run1"),
        observer: id("observer"),
        old_generation: 1,
        new_generation: 2,
        old_head: p.runtime.head_digest,
        new_head: c.runtime.head_digest,
        physical: p.runtime.weights_digest,
        queries: original.iter().map(key).collect(),
        issue: point(&original[2]).digest(),
    }
}

// The only inputs returned for rebuilding are the exact authorized requests.
// The digest of the prior state is a precondition, never the child's checkpoint.
struct Replay {
    plan: Digest32,
    requests: Vec<CellStepInputV1>,
}

fn authorize(
    owner: &mut JournalOwner,
    p: &Config,
    c: &Config,
    allow: &Allow,
    steps: &[CellStepInputV1],
) -> Option<Replay> {
    let a = p.native.role();
    let b = c.native.role();
    if allow.old != p.semantic_digest().ok()?
        || allow.new != c.semantic_digest().ok()?
        || allow.old_head != p.runtime.head_digest
        || allow.new_head != c.runtime.head_digest
        || allow.physical != p.runtime.weights_digest
        || allow.physical != c.runtime.weights_digest
        || allow.old_generation != a.generation.get()
        || allow.new_generation != b.generation.get()
        || allow.new_generation != allow.old_generation.checked_add(1)?
        || allow.queries.len() != 3
        || steps.len() != 3
        || allow.scope != scope("run1")
        || allow.observer != id("observer")
        || allow.old_head == allow.new_head
        || allow.old == allow.new
    {
        return None;
    }
    for cfg in [p, c] {
        let role = cfg.native.role();
        if cfg.native.family() != CellFamilyV1::Perception
            || role.role != CellRoleV1::Representation
            || role.evidence_owner != allow.observer
            || role.owner_module != id("proposal")
            || role.scope_digest != allow.scope.digest()
            || role.generation != cfg.runtime.generation
            || role.parameter_bundle_digest != cfg.bundle_digest
            || role.capability_profile.update_mode != CellUpdateModeV1::InferenceOnly
        {
            return None;
        }
    }
    let history = owner.witnessed_history(&allow.queries).ok()?;
    if history.checkpoints.len() != 3
        || history.observed_current_head != allow.queries[2].commit_frame_anchor
        || history.checkpoints[2].partition_snapshot != owner.snapshot(&allow.scope).ok()?
        || owner.pending_inference(&allow.scope).ok()?.is_some()
    {
        return None;
    }
    let mut proof = b"trial.host.history.g1.g2.prefix3.v1".to_vec();
    for v in [
        history.journal_header_digest,
        allow.old,
        allow.new,
        allow.source,
        allow.scope.digest(),
        allow.old_head,
        allow.new_head,
        allow.physical,
        allow.issue,
    ] {
        proof.extend_from_slice(v.as_array());
    }
    for n in [
        allow.writer_epoch,
        allow.old_generation,
        allow.new_generation,
    ] {
        proof.extend_from_slice(&n.to_be_bytes());
    }
    let mut previous = Digest32::ZERO;
    for (i, (step, event)) in steps.iter().zip(&history.checkpoints).enumerate() {
        let s = &event.partition_snapshot;
        let cp = s.checkpoint.as_ref()?;
        let r = &event.receipt;
        if key(event) != allow.queries[i]
            || step.scope != allow.scope
            || s.scope != allow.scope
            || s.definition_digest != allow.old
            || s.source_frontier != allow.source
            || s.writer_epoch != allow.writer_epoch
            || s.revision != i as u64 + 1
            || cp.sequence() != s.revision
            || cp.monotonic_micros() != step.monotonic_micros
            || previous != r.checkpoint_before
            || cp.digest() != r.checkpoint_after
            || r.authority != AuthorityPosture::DENY_ALL
            || r.deadline_exceeded
            || r.source_frontier != allow.source
            || r.bundle_digest != p.bundle_digest
            || r.semantic_request_digest != canonical_cell_step_request_digest_v1(p, step).ok()?
        {
            return None;
        }
        let evidence = p
            .role_evidence_digest(owner, step, Digest32::of_bytes(&step.observation))
            .ok()?;
        proof.extend_from_slice(&event.commit_frame_anchor.sequence.to_be_bytes());
        for v in [
            event.commit_frame_anchor.checkpoint_digest,
            r.semantic_request_digest,
            r.checkpoint_after,
            evidence,
            canonical_cell_step_request_digest_v1(c, step).ok()?,
        ] {
            proof.extend_from_slice(v.as_array());
        }
        previous = cp.digest();
    }
    if previous != allow.issue {
        return None;
    }
    Some(Replay {
        plan: migration(p, c, Digest32::of_bytes(&proof)),
        requests: steps.to_vec(),
    })
}

fn deny_controls(
    owner: &mut JournalOwner,
    p: &Config,
    c: &Config,
    allow: &Allow,
    steps: &[CellStepInputV1],
) -> usize {
    let mut count = 0;
    let before = snapshot(owner);
    for i in 0..14 {
        let mut bad = allow.clone();
        match i {
            0 => bad.observer = id("proposal"),
            1 => bad.writer_epoch = 2,
            2 => bad.old_generation = 2,
            3 => bad.new_generation = 1,
            4 => bad.source = d("other"),
            5 => bad.scope = scope("run2"),
            6 => bad.physical = d("other"),
            7 => bad.old = bad.new,
            8 => bad.new = bad.old,
            9 => bad.old_head = bad.new_head,
            10 => bad.new_head = bad.old_head,
            11 => bad.issue = d("other"),
            12 => bad.queries.swap(0, 1),
            _ => bad.queries[0].commit_frame_anchor.checkpoint_digest = d("other"),
        };
        assert!(authorize(owner, p, c, &bad, steps).is_none());
        count += 1;
    }
    for i in 0..6 {
        let mut bad = steps.to_vec();
        match i {
            0 => bad[1].observation[0] ^= 1,
            1 => bad[1].scope = scope("run2"),
            2 => bad[1].source_frontier = d("other"),
            3 => bad[0].candidates[0].allowed = false,
            4 => bad[1].monotonic_micros += 1,
            _ => bad.swap(0, 1),
        }
        assert!(authorize(owner, p, c, allow, &bad).is_none());
        count += 1;
    }
    assert!(before == snapshot(owner));
    count
}

// Detached numerical counterfactual. The unchanged Q30 recurrence receives a
// G2 drive on G1 state. No owner or child receives this arithmetic checkpoint.
fn shadow(cfg: &Config, last: &Observation, next: &Observation, step: &CellStepInputV1) -> Point {
    let prior = point(last);
    let tick = CellKernelTickV1 {
        scope_digest: step.scope.digest(),
        objective_digest: step.objective_digest,
        ndu_digest: step.ndu_snapshot_digest,
        body_digest: cfg.bundle_digest,
        input_digest: d("detached-shadow-only"),
        sequence: 4,
        monotonic_micros: step.monotonic_micros,
        drive_q24: next.receipt.representation.drive_q24.clone(),
        prediction_q24: vec![0; WIDTH],
    };
    checked(cfg.native.step(&tick, Some(prior))).0
}

fn wire(bytes: &mut Vec<u8>, cp: &Point, row: &Observation) {
    let u = &row.receipt.representation.drive_q24;
    assert!(cp.state_q30().len() == WIDTH && cp.signals_q24().len() == WIDTH && u.len() == WIDTH);
    for ((&x, s), y) in u.iter().zip(cp.state_q30()).zip(cp.signals_q24()) {
        bytes.extend_from_slice(&x.to_le_bytes());
        for t in s {
            bytes.extend_from_slice(&t.to_le_bytes());
        }
        bytes.extend_from_slice(&y.to_le_bytes());
    }
}

fn differs(a: &Point, b: &Point) -> (usize, usize, usize) {
    let words = a
        .state_q30()
        .iter()
        .flatten()
        .zip(b.state_q30().iter().flatten())
        .filter(|(x, y)| x != y)
        .count();
    let signals = a
        .signals_q24()
        .zip(b.signals_q24())
        .filter(|(x, y)| x != y)
        .count();
    let decision = |p: &Point| {
        let mut best = (0, 10);
        for (i, x) in p.signals_q24().enumerate() {
            if x > best.0 {
                best = (x, i);
            }
        }
        best.1
    };
    (words, signals, usize::from(decision(a) != decision(b)))
}

fn changed(prefix: &[u8], x: &ReaderPort, y: &ReaderPort) -> usize {
    assert!(prefix.len() == 3072);
    prefix
        .chunks_exact(1024)
        .filter(|obs| {
            let data: Vec<i64> = obs
                .chunks_exact(4)
                .map(|v| (i64::from(u32::from_le_bytes(checked(v.try_into()))) - U) * 16)
                .collect();
            let a = checked(distances(&data, &x.head));
            let b = checked(distances(&data, &y.head));
            assert!(a[1..] == b[1..]);
            margins(a) != margins(b)
        })
        .count()
}

fn disk(path: &Path, g: u64) -> Vec<u8> {
    let base = state_dir(path, g);
    let mut bytes = checked(fs::read(base.join("journal")));
    bytes.extend_from_slice(&checked(fs::read(base.join("witness"))));
    bytes
}

// A short-lived test process validates the selected child state and commits
// the next observation. It exits without returning a receipt or running Drop.
fn guest(root: PathBuf) {
    let env = |key| checked(std::env::var(key));
    let tmp = std::env::temp_dir();
    assert!(root.starts_with(&tmp) && checked(fs::canonicalize(&root)) == root);
    let tag = env("REBUILD_TAG");
    let pin = checked(PINS.into_iter().find(|p| p.0 == tag).ok_or("tag"));
    let (all, _, mut y) = read_pair(pin);
    let idx = checked(env("REBUILD_ORDINAL").parse::<usize>());
    assert!(idx < 360);
    let seq = &all[4096 * idx..4096 * (idx + 1)];
    let mut active = checked(open_journal(&root, &y.0, false));
    let state = snapshot(&active);
    let cp = checked(state.checkpoint.as_ref().ok_or("child prefix"));
    assert!(cp.sequence() == 3 && state.revision == 3 && state.scope == scope("run1"));
    assert!(state.writer_epoch == 1 && state.source_frontier == d("frontier"));
    assert!(state.definition_digest == checked(y.0.semantic_digest()));
    assert!(cp.digest().to_string() == env("REBUILD_PREFIX"));
    let before = retry(&active, &y, &request_for(2, seq));
    assert!(point(&before) == cp && y.1.rows.is_empty());
    let event = dispatch(&mut active, &mut y, &request_for(3, seq));
    assert!(
        point(&event).sequence() == 4
            && event.receipt.checkpoint_before == cp.digest()
            && y.1.rows.len() == 1
    );
    std::process::exit(79);
}

fn one_scale(pins: Locks) {
    let tag = pins.0;
    let (all, mut x, mut y) = read_pair(pins);
    let mut transcript = Vec::new();
    let mut prefix = 0;
    let mut changed_steps = 0;
    let mut rejected = 0;
    let mut db_bytes = [0usize; 2];
    let mut times = [0u128; 7];
    let mut diff = [[0usize; 5]; 4];
    let mut selected = [0usize; 2];
    let mut baseline_calls = 0;
    let mut reset_calls = 0;
    let mut steps_verified = 0;
    let mut restarts = 0;
    let mut policy = Vec::new();
    for (ordinal, seq) in all.chunks_exact(4096).enumerate() {
        let unequal = changed(&seq[..3072], &x.1, &y.1);
        if unequal == 0 {
            continue;
        }
        prefix += 1;
        changed_steps += unequal;
        let f = Fixture::new();
        let src = f.0.join("archived");
        let dst = f.0.join("replay");
        let reference = f.0.join("independent");
        let reset = f.0.join("reset");
        let old_steps: Vec<_> = (0..3).map(|i| request_for(i, seq)).collect();
        let next = request_for(3, seq);
        let mut owner = open_new(&src, &x.0);
        let mut old: Vec<_> = old_steps
            .iter()
            .map(|q| dispatch(&mut owner, &mut x, q))
            .collect();
        let allow = seal(&x.0, &y.0, &old);
        drop(owner);
        let frozen = disk(&src, 1);
        db_bytes[0] += frozen.len();

        let t = Instant::now();
        let mut original = checked(open_journal(&src, &x.0, false));
        let approved = checked(
            authorize(&mut original, &x.0, &y.0, &allow, &old_steps).ok_or("replay rejected"),
        );
        times[0] += t.elapsed().as_micros();
        policy.extend_from_slice(approved.plan.as_array());
        assert!(checked(original.witnessed_history(&allow.queries)).checkpoints == old);
        let calls = y.1.rows.len();
        rejected += deny_controls(&mut original, &x.0, &y.0, &allow, &old_steps);
        let after = CellKernelFrontierV1 {
            scope: next.scope.digest(),
            objective: next.objective_digest,
            body: y.0.bundle_digest,
            sequence: 4,
            monotonic_micros: next.monotonic_micros,
        };
        let before = CellKernelFrontierV1 {
            body: x.0.bundle_digest,
            ..after
        };
        checked(x.0.native.validate_frontier(&before, Some(point(&old[2]))));
        assert!(matches!(
            y.0.native.validate_frontier(&after, Some(point(&old[2]))),
            Err(CellExecutionError::StateTransitionRejected)
        ));
        assert!(y.1.rows.len() == calls && !dst.exists());

        let t = Instant::now();
        let mut child = open_new(&dst, &y.0);
        assert!(snapshot(&child).checkpoint.is_none());
        let mut events = vec![dispatch(&mut child, &mut y, &approved.requests[0])];
        drop(child);
        times[1] += t.elapsed().as_micros();

        let t = Instant::now();
        let refreshed =
            checked(authorize(&mut original, &x.0, &y.0, &allow, &old_steps).ok_or("revalidation"));
        assert!(approved.plan == refreshed.plan && approved.requests == refreshed.requests);
        let mut resumed = checked(open_journal(&dst, &y.0, false));
        assert!(retry(&resumed, &y, &refreshed.requests[0]) == events[0]);
        assert!(y.1.rows.len() == calls + 1);
        times[2] += t.elapsed().as_micros();
        let t = Instant::now();
        for q in &refreshed.requests[1..] {
            events.push(dispatch(&mut resumed, &mut y, q));
        }
        assert!(y.1.rows.len() == calls + 3);
        checked(
            y.0.native
                .validate_frontier(&after, Some(point(&events[2]))),
        );
        assert!(
            x.0.native
                .validate_frontier(&before, Some(point(&events[2])))
                .is_err()
        );
        for (u, v) in old.iter().zip(&events) {
            assert!(
                point(u).digest() != point(v).digest()
                    && u.receipt.semantic_request_digest != v.receipt.semantic_request_digest
                    && u.partition_snapshot.definition_digest
                        != v.partition_snapshot.definition_digest
            );
        }
        drop(resumed);
        times[1] += t.elapsed().as_micros();
        db_bytes[1] += disk(&dst, 2).len();

        let t = Instant::now();
        let outcome=checked(Command::new(checked(std::env::current_exe()))
            .args(["--exact","cell_journal::tests::temporal::event::spoken::restart::rebuild::history_rebuild",
                   "--test-threads=1"])
            .env("REBUILD_GUEST",&dst).env("REBUILD_TAG",tag)
            .env("REBUILD_ORDINAL",ordinal.to_string())
            .env("REBUILD_PREFIX",point(&events[2]).digest().to_string()).output());
        assert_eq!(outcome.status.code(), Some(79));
        restarts += 1;
        times[3] += t.elapsed().as_micros();

        let t = Instant::now();
        let mut recovered = checked(open_journal(&dst, &y.0, false));
        events.push(retry(&recovered, &y, &next));
        let queries: Vec<_> = events.iter().map(key).collect();
        assert!(checked(recovered.witnessed_history(&queries)).checkpoints == events);
        assert!(y.1.rows.len() == calls + 3);
        drop(recovered);
        times[4] += t.elapsed().as_micros();
        let child_log = disk(&dst, 2);

        let (_, _, mut independent) = read_pair(pins);
        let mut control = open_new(&reference, &independent.0);
        let t = Instant::now();
        for (j, event) in events.iter().enumerate() {
            let expected = dispatch(&mut control, &mut independent, &request_for(j, seq));
            equivalent(event, &expected);
            steps_verified += 1;
        }
        times[5] += t.elapsed().as_micros();
        baseline_calls += independent.1.rows.len();
        assert!(disk(&src, 1) == frozen);
        drop(original);

        let t = Instant::now();
        let mut restored = checked(open_journal(&src, &x.0, false));
        let previous = retry(&restored, &x, &old_steps[2]);
        assert!(previous == old[2]);
        times[6] += t.elapsed().as_micros();
        old.push(dispatch(&mut restored, &mut x, &next));
        assert!(authorize(&mut restored, &x.0, &y.0, &allow, &old_steps).is_none());
        assert!(checked(restored.witnessed_history(&allow.queries)).checkpoints == old[..3]);
        assert!(disk(&dst, 2) == child_log);
        let (_, _, mut fresh) = read_pair(pins);
        let mut zero = open_new(&reset, &fresh.0);
        let short = dispatch(&mut zero, &mut fresh, &next);
        reset_calls += fresh.1.rows.len();
        assert!(point(&short).sequence() == 1 && short.receipt.checkpoint_before == Digest32::ZERO);
        let shadow_state = shadow(&x.0, &old[2], &events[3], &next);
        for item in old.iter().chain(&events) {
            wire(&mut transcript, point(item), item);
        }
        wire(&mut transcript, &shadow_state, &events[3]);
        wire(&mut transcript, point(&short), &short);
        for (i, (left, right)) in [
            (point(&old[2]), point(&events[2])),
            (point(&old[3]), point(&events[3])),
            (&shadow_state, point(&events[3])),
            (point(&short), point(&events[3])),
        ]
        .into_iter()
        .enumerate()
        {
            let (words, signals, decisions) = differs(left, right);
            diff[i][0] += words;
            diff[i][1] += signals;
            diff[i][2] += decisions;
            diff[i][3] += usize::from(words > 0);
            diff[i][4] += usize::from(signals > 0);
        }
        for (i, o) in [&old[3], &short].into_iter().enumerate() {
            selected[i] +=
                usize::from(o.receipt.selected_candidate != events[3].receipt.selected_candidate);
        }
    }
    assert!(prefix > 0 && transcript.len() == 5280 * prefix && policy.len() == 32 * prefix);
    assert!(
        rejected == 20 * prefix && x.1.rows.len() == 4 * prefix && y.1.rows.len() == 3 * prefix
    );
    assert!(
        baseline_calls == 4 * prefix
            && reset_calls == prefix
            && restarts == prefix
            && steps_verified == 4 * prefix
    );
    let mut line = format!(
        "REPLAY,{tag},{prefix},{changed_steps},{rejected},{restarts},{steps_verified},{baseline_calls},{reset_calls},{},{},{},{},{},{},{},{}",
        x.1.rows.len(),
        y.1.rows.len(),
        Digest32::of_bytes(&transcript),
        Digest32::of_bytes(&policy),
        db_bytes[0],
        db_bytes[1],
        selected[0],
        selected[1]
    );
    for field in diff.iter().flatten() {
        line.push_str(&format!(",{field}"));
    }
    for field in times {
        line.push_str(&format!(",{field}"));
    }
    checked(writeln!(std::io::stderr().lock(), "{line}"));
}

#[test]
fn history_rebuild() {
    if let Ok(root) = std::env::var("REBUILD_GUEST") {
        guest(PathBuf::from(root));
        return;
    }
    for pins in PINS {
        one_scale(pins);
    }
}
