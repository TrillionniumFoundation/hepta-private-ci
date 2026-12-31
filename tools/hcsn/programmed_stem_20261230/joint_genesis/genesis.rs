use crate::bank::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use serde_json::{Value, json};
type Child = CellTemporalSplitChildV1;
type Genesis = CellTemporalSplitGenesisV1;
type Fence = CellTemporalSplitFenceRequestV1;

fn children(b: &Bank, s: &Spec) -> Vec<Child> {
    let parent = b.mapping(s.scope.cell_id.as_str());
    let names = if s.scope.cell_id.as_str() == "root" {
        ["short", "long"]
    } else {
        ["urgent", "middle"]
    };
    names
        .iter()
        .map(|n| {
            let indices = b
                .mapping(n)
                .iter()
                .map(|k| parent.iter().position(|x| x == k).unwrap())
                .collect();
            Child {
                partition: b.spec(n, s.definition.native.generation.get() + 1),
                indices,
            }
        })
        .collect()
}
fn specs(c: &[Child]) -> Vec<Spec> {
    c.iter().map(|v| v.partition.clone()).collect()
}
fn authorized(b: &Bank, s: &Spec, c: &[Child]) -> bool {
    children(b, s) == c
}
fn bootstrap(name: &str, g: u64, genesis: Genesis) -> Journal {
    Journal::open_with_split_genesis(file(name, true), witness(name, g, true), genesis, MAX)
        .unwrap()
}
fn reopen(
    name: &str,
    g: u64,
    s: &Spec,
    c: &[Child],
    stamp: Digest32,
) -> Result<Journal, CellExecutionError> {
    Journal::reopen_with_split_genesis(
        file(name, false),
        witness(name, g, false),
        s.clone(),
        specs(c),
        stamp,
        MAX,
    )
}
fn ticket(s: &Spec, age: usize, c: &[Child], stamp: Digest32) -> Fence {
    let item = input(s, age);
    Fence {
        scope: s.scope.clone(),
        source_request_digest: canonical_cell_step_request_digest_v1(&s.definition, &item).unwrap(),
        source_operation_id: item.operation_id,
        migration_operation_id: id(&format!("split.{}", s.scope.cell_id.as_str())),
        children: c.to_vec(),
        expected_genesis_digest: stamp,
    }
}
fn preview(j: &Journal, t: &Fence) -> Result<Genesis, CellExecutionError> {
    j.prepare_split_genesis(
        &t.scope,
        &t.source_operation_id,
        t.source_request_digest,
        t.migration_operation_id.clone(),
        t.children.clone(),
    )
}
fn cp(j: &Journal, s: &Spec) -> TemporalTraceCheckpointV2 {
    j.snapshot(&s.scope).unwrap().checkpoint.unwrap()
}
fn state(b: &Bank, s: &Spec, x: &TemporalTraceCheckpointV2, age: usize) -> usize {
    let map = b.mapping(s.scope.cell_id.as_str());
    assert_eq!(x.sequence(), age as u64 + 1);
    assert_eq!(x.monotonic_micros(), (age as u64 + 1) * TAU);
    assert_eq!(x.trace_q61().len(), map.len());
    let mut n = 0;
    for (i, &a) in map.iter().enumerate() {
        let v = b.expect(a, age);
        assert_eq!(x.trace_q61()[i], v);
        if a < 32 {
            assert_eq!(x.trace_q24().nth(i).unwrap() > 0, age <= b.limit[a]);
            n += 1;
        }
    }
    n
}
fn tick(b: &Bank, j: &mut Journal, s: &Spec, age: usize, summary: &mut Vec<u8>) -> usize {
    let receipt = commit(b, j, s, age);
    let map = b.mapping(s.scope.cell_id.as_str());
    assert_eq!(receipt.selected_candidate, b.pick(&map, age));
    let x = cp(j, s);
    assert_eq!(receipt.checkpoint_after, x.digest());
    let trace = x
        .trace_q61()
        .iter()
        .flat_map(|v| v.to_le_bytes())
        .collect::<Vec<_>>();
    summary.extend_from_slice(hash(&trace).as_array());
    state(b, s, &x, age)
}
fn inherited(
    b: &Bank,
    j: &Journal,
    source: &TemporalTraceCheckpointV2,
    c: &[Child],
    age: usize,
) -> usize {
    let receipt = j.split_genesis_receipt().unwrap();
    assert_eq!(receipt.source_checkpoint_digest, source.digest());
    let mut differences = 0;
    for (k, target) in c.iter().enumerate() {
        let snap = j.snapshot(&target.partition.scope).unwrap();
        assert_eq!(snap.revision, 1);
        let x = snap.checkpoint.unwrap();
        assert_eq!(receipt.child_checkpoint_digests[k], x.digest());
        state(b, &target.partition, &x, age);
        for (local, &parent) in target.indices.iter().enumerate() {
            assert_eq!(x.trace_q61()[local], source.trace_q61()[parent]);
            differences += usize::from(
                x.trace_q61()[local] != (source.trace_q24().nth(parent).unwrap() as i128) * F,
            )
        }
    }
    differences
}

fn migrate(
    b: &Bank,
    j: &mut Journal,
    s: &Spec,
    c: &[Child],
    age: usize,
    name: &str,
) -> (Journal, usize) {
    assert!(authorized(b, s, c));
    let mut t = ticket(s, age, c, Digest32::ZERO);
    let shadow = preview(j, &t).unwrap();
    assert!(j.require_writable(&s.scope).is_ok());
    assert!(j.parent_fence_receipt(&s.scope).unwrap().is_none());
    let old = cp(j, s);
    t.expected_genesis_digest = shadow.identity();
    let (sealed, f) = j.fence_split_genesis(t.clone()).unwrap();
    assert_eq!(shadow, sealed);
    assert_eq!(f.source_checkpoint_digest, old.digest());
    assert_eq!(
        f.fence_frame_anchor.sequence,
        f.source_observed_anchor.sequence + 1
    );
    assert_eq!(j.fence_split_genesis(t.clone()).unwrap().1, f);
    assert_eq!(blocked(j, s, age + 1), CellExecutionError::PartitionFenced);
    assert_eq!(
        j.reset_at_frontier(&s.scope, tag("reset"), 2),
        Err(CellExecutionError::PartitionFenced)
    );
    assert_eq!(cp(j, s), old);
    let mut conflicting = t.clone();
    conflicting.migration_operation_id = id("different");
    assert!(j.fence_split_genesis(conflicting).is_err());
    let new = bootstrap(name, s.definition.native.generation.get() + 1, sealed);
    let proof = new.split_genesis_receipt().unwrap();
    assert_eq!(proof.genesis_digest, f.genesis_digest);
    assert_eq!(proof.source_frame_anchor, f.source_observed_anchor);
    assert_eq!(proof.source_operation_id, f.source_operation_id);
    assert_eq!(proof.source_request_digest, f.source_request_digest);
    assert_eq!(
        proof.source_journal_header_digest,
        f.source_journal_header_digest
    );
    let n = inherited(b, &new, &old, c, age);
    (new, n)
}

fn negative(b: &Bank, j: &mut Journal, s: &Spec, other: &Spec, c: &[Child]) -> Value {
    let mut t = ticket(s, 1, c, Digest32::ZERO);
    let old = cp(j, s);
    let before = preview(j, &t).unwrap();
    assert!(preview(j, &ticket(s, 0, c, Digest32::ZERO)).is_err());
    let mut invalid = 0;
    for case in 0..9 {
        let mut q = t.clone();
        match case {
            0 => q.source_request_digest = tag("unrelated"),
            1 => q.children[0].indices[0] = q.children[1].indices[0],
            2 => q.children[0].indices[0] = 1000,
            3 => {
                q.children[0].indices.pop();
            }
            4 => q.children[0].partition.scope.principal_digest = tag("other"),
            5 => q.children[0].partition.writer_epoch += 1,
            6 => {
                q.children[0]
                    .partition
                    .definition
                    .runtime
                    .calibration
                    .expires_after_sequence = 2
            }
            7 => {
                q.children.pop();
            }
            8 => {
                q.children[0].partition.definition.runtime.encoder_digest = tag("different.encoder")
            }
            _ => unreachable!(),
        }
        assert!(preview(j, &q).is_err(), "case {case}");
        invalid += 1;
    }
    let mut drift = t.clone();
    let map = b.mapping("root");
    let a = c[0]
        .indices
        .iter()
        .position(|&i| map[i] < 32 && b.limit[map[i]] == 0)
        .unwrap();
    let z = c[1]
        .indices
        .iter()
        .position(|&i| map[i] < 32 && b.limit[map[i]] == 15)
        .unwrap();
    drift.children[0].indices[a] = c[1].indices[z];
    drift.children[1].indices[z] = c[0].indices[a];
    let wrong = preview(j, &drift).unwrap();
    assert_ne!(wrong.identity(), before.identity());
    assert!(!authorized(b, s, &drift.children));
    // A disjoint permutation is numerically legal. Only the host knows its semantic meaning.
    let mut isolated = bootstrap("misaligned", 2, wrong);
    let mut wrong_sign = 0;
    for item in c {
        let x = cp(&isolated, &item.partition);
        let ids = b.mapping(item.partition.scope.cell_id.as_str());
        wrong_sign += x
            .trace_q61()
            .iter()
            .enumerate()
            .filter(|&(i, v)| (*v > 0) != (b.expect(ids[i], 1) > 0))
            .count();
    }
    assert_eq!(wrong_sign, 2);
    let child = &c[0].partition;
    isolated
        .reset_at_frontier(&child.scope, tag("different.frontier"), 2)
        .unwrap();
    assert!(
        isolated
            .snapshot(&child.scope)
            .unwrap()
            .checkpoint
            .is_none()
    );
    let mut erased = child.clone();
    erased.source_frontier = tag("different.frontier");
    erased.writer_epoch = 2;
    let reset_step = commit(b, &mut isolated, &erased, 2);
    let lost = cp(&isolated, &erased);
    assert_eq!(lost.sequence(), 1);
    let n = b
        .mapping("short")
        .iter()
        .enumerate()
        .filter(|&(j, &i)| i < 32 && (lost.trace_q61()[j] > 0) != (b.expect(i, 2) > 0))
        .count();
    assert_eq!(n, 12);
    assert_eq!(reset_step.selected_candidate, id("abstain"));
    assert!(j.require_writable(&s.scope).is_ok());
    assert_eq!(cp(j, s), old);
    // A healthy sibling commit moves the shared anchor even though source state is unchanged.
    t.expected_genesis_digest = before.identity();
    commit(b, j, other, 2);
    assert_eq!(cp(j, s), old);
    assert_eq!(
        j.fence_split_genesis(t.clone()),
        Err(CellExecutionError::CommitConflict)
    );
    assert_ne!(preview(j, &t).unwrap().identity(), before.identity());
    assert!(j.require_writable(&s.scope).is_ok());
    let stale = bootstrap("isolated-shadow", 2, before);
    assert_eq!(inherited(b, &stale, &old, c, 1), 32);
    json!({"invalid":invalid,"superseded_operation_rejected":true,"unfenced_shadow_can_open":true,
   "misaligned_but_complete_accepted_by_native":true,"misaligned_sign_errors":wrong_sign,
   "host_binding_rejected":true,"reset_erased_unfenced_child":true,"reset_sign_errors":n,
   "sibling_superseded_prior_anchor":true})
}

fn record(b: &Bank, root: &Journal, child: &Journal, grand: &Journal) -> Vec<String> {
    let src = b.spec("root", 1);
    let short = b.spec("short", 2);
    let f1 = root.parent_fence_receipt(&src.scope).unwrap().unwrap();
    let f2 = child.parent_fence_receipt(&short.scope).unwrap().unwrap();
    let g1 = child.split_genesis_receipt().unwrap();
    let g2 = grand.split_genesis_receipt().unwrap();
    assert_eq!(g1.genesis_digest, f1.genesis_digest);
    assert_eq!(g2.genesis_digest, f2.genesis_digest);
    vec![
        f1.genesis_digest,
        f2.genesis_digest,
        g1.genesis_frame_anchor.checkpoint_digest,
        g2.genesis_frame_anchor.checkpoint_digest,
        cp(root, &src).digest(),
        cp(child, &short).digest(),
        cp(child, &b.spec("long", 2)).digest(),
        cp(grand, &b.spec("urgent", 3)).digest(),
        cp(grand, &b.spec("middle", 3)).digest(),
    ]
    .into_iter()
    .map(|v| v.to_string())
    .collect()
}
pub fn inspect(b: &Bank) -> Value {
    let src = b.spec("root", 1);
    let other = b.spec("sibling", 1);
    let c = children(b, &src);
    let root = match Journal::open(
        file("parent", false),
        witness("parent", 1, false),
        vec![src.clone(), other],
        MAX,
    ) {
        Ok(v) => v,
        Err(e) => return json!({"rejected":"parent","reason":format!("{e:?}")}),
    };
    let Some(f) = root.parent_fence_receipt(&src.scope).unwrap() else {
        return json!({"parent_writable":root.require_writable(&src.scope).is_ok()});
    };
    assert!(root.require_writable(&src.scope).is_err());
    let child = match reopen("child", 2, &src, &c, f.genesis_digest) {
        Ok(v) => v,
        Err(e) => return json!({"rejected":"child","reason":format!("{e:?}")}),
    };
    let long = cp(&child, &c[1].partition);
    assert!(
        child
            .parent_fence_receipt(&c[0].partition.scope)
            .unwrap()
            .is_some()
    );
    state(b, &c[1].partition, &long, long.sequence() as usize - 1);
    json!({"parent_writable":false,"long_sequence":long.sequence()})
}
pub fn first(b: &Bank) -> Value {
    let src = b.spec("root", 1);
    let other = b.spec("sibling", 1);
    let c = children(b, &src);
    let short = &c[0].partition;
    let long = &c[1].partition;
    let d = children(b, short);
    let mut root = Journal::open(
        file("parent", true),
        witness("parent", 1, true),
        vec![src.clone(), other.clone()],
        MAX,
    )
    .unwrap();
    let mut bytes = vec![];
    let mut count = 0;
    for age in 0..=1 {
        count += tick(b, &mut root, &src, age, &mut bytes);
    }
    let negative = negative(b, &mut root, &src, &other, &c);
    drop(root);
    std::fs::copy("parent", "before").unwrap();
    std::fs::copy("parent.anchor", "before.anchor").unwrap();
    let mut root = Journal::open(
        file("parent", false),
        witness("parent", 1, false),
        vec![src.clone(), other.clone()],
        MAX,
    )
    .unwrap();
    let initial = cp(&root, &src);
    let (mut child, residual) = migrate(b, &mut root, &src, &c, 1, "child");
    assert_eq!(residual, 32);
    let parent_fence = root.parent_fence_receipt(&src.scope).unwrap().unwrap();
    commit(b, &mut root, &other, 3);
    assert_eq!(cp(&root, &src), initial);
    assert_eq!(
        root.parent_fence_receipt(&src.scope).unwrap().unwrap(),
        parent_fence
    );
    assert_eq!(
        blocked(&child, short, 1),
        CellExecutionError::StateTransitionRejected
    );
    for target in &c {
        count += tick(b, &mut child, &target.partition, 2, &mut bytes);
    }
    let frozen = cp(&child, short);
    let (mut grand, residual2) = migrate(b, &mut child, short, &d, 2, "grand");
    assert_eq!(residual2, 16);
    let grand_origin = grand.split_genesis_receipt().unwrap();
    let mut other_unchanged = 0;
    let mut grants = vec![];
    for age in 3..=16 {
        let before = cp(&grand, &d[1].partition);
        count += tick(b, &mut grand, &d[0].partition, age, &mut bytes);
        assert_eq!(cp(&grand, &d[1].partition), before);
        other_unchanged += 1;
        count += tick(b, &mut grand, &d[1].partition, age, &mut bytes);
        count += tick(b, &mut child, long, age, &mut bytes);
        assert_eq!(cp(&child, short), frozen);
        assert_eq!(cp(&root, &src), initial);
        let map =
            |s: &Spec| b.pick(&b.mapping(s.scope.cell_id.as_str()), age).as_str() != "abstain";
        grants.push([map(&d[0].partition), map(&d[1].partition), map(long)]);
    }
    assert_eq!(count, 544);
    assert_eq!(grand.split_genesis_receipt().unwrap(), grand_origin);
    assert_eq!(bytes.len(), 46 * 32);
    json!({"verified_context_ages":count,"routed_steps":bytes.len()/32,"trace_digest":hash(&bytes).to_string(), "live_bindings":record(b,&root,&child,&grand),
 "lost_if_q24":[residual,residual2],"other_partition_unmodified":other_unchanged,
 "parent_fenced":true,"second_parent_fenced":true,"sibling_after_fence":true,
 "isolation_checks":negative,"advice_available_ages_3_to_16":grants,
 "time_regression_refused":true,"reset_after_fence_refused":true})
}

pub fn cold(b: &Bank) -> Value {
    let src = b.spec("root", 1);
    let other = b.spec("sibling", 1);
    let c = children(b, &src);
    let short = &c[0].partition;
    let long = &c[1].partition;
    let d = children(b, short);
    let mut root = Journal::open(
        file("parent", false),
        witness("parent", 1, false),
        vec![src.clone(), other],
        MAX,
    )
    .unwrap();
    let x = root.parent_fence_receipt(&src.scope).unwrap().unwrap();
    let (program, copy) = root
        .fence_split_genesis(ticket(&src, 1, &c, x.genesis_digest))
        .unwrap();
    assert_eq!(x, copy);
    assert_eq!(blocked(&root, &src, 2), CellExecutionError::PartitionFenced);
    assert!(reopen("child", 2, &src, &c, tag("wrong-genesis")).is_err());
    let mut inverse = c.clone();
    inverse.reverse();
    assert!(reopen("child", 2, &src, &inverse, x.genesis_digest).is_err());
    assert!(
        Journal::open(
            file("child", false),
            witness("child", 2, false),
            specs(&c),
            MAX
        )
        .is_err()
    );
    let mut child = reopen("child", 2, &src, &c, x.genesis_digest).unwrap();
    assert_eq!(
        child.split_genesis_receipt().unwrap().genesis_digest,
        program.identity()
    );
    assert_eq!(
        blocked(&child, short, 3),
        CellExecutionError::PartitionFenced
    );
    let y = child.parent_fence_receipt(&short.scope).unwrap().unwrap();
    assert_eq!(
        child
            .fence_split_genesis(ticket(short, 2, &d, y.genesis_digest))
            .unwrap()
            .1,
        y
    );
    let mut grand = reopen("grand", 3, short, &d, y.genesis_digest).unwrap();
    assert_eq!(
        grand.split_genesis_receipt().unwrap().genesis_digest,
        y.genesis_digest
    );
    let mut count = state(b, &src, &cp(&root, &src), 1);
    count += state(b, short, &cp(&child, short), 2);
    count += state(b, long, &cp(&child, long), 16);
    for item in &d {
        count += state(b, &item.partition, &cp(&grand, &item.partition), 16);
    }
    let bindings = record(b, &root, &child, &grand);
    let mut extra = vec![];
    for item in &d {
        tick(b, &mut grand, &item.partition, 17, &mut extra);
    }
    tick(b, &mut child, long, 17, &mut extra);
    assert_eq!(count, 80);
    json!({"reopened":3,"fences_confirmed":2,"readback_coordinates":count,"continued":3,
 "wrong_genesis_refused":true,"target_order_refused":true,"wrong_codec_refused":true,
 "trace_after":hash(&extra).to_string(),"live_bindings":bindings})
}
