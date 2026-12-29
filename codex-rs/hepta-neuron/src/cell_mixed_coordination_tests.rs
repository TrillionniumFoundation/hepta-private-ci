//! Opt-in fixture linking two exclusively opened owners. The source only
//! fences the two named partitions. A replacement needs separate admission.
use super::*;
use pretty_assertions::assert_eq;

const ENV: &str = "HEPTA_TEST_MIXED_COORDINATOR";
const SELECTOR: &str = "cell_journal::tests::temporal::mixed::successor::process::coordination::consumer_holds_across_the_gap_and_resumes_one_reset_per_reopen";
const SLOTS_USED: [usize; 2] = [MEMORY, PLASTICITY];

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
enum State {
    Live,
    Hold,
    Reset(usize),
    Closed,
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
enum Slot {
    Current,
    Retired,
    Other,
}

// This fixed rehearsal authorizes retirement of run2 only. A later source
// cannot move run2 forward or serve as evidence that an earlier reset ran.
fn classify(trial: Trial, source: [Slot; 2], consumer: [Slot; 2]) -> State {
    if source == [Slot::Current; 2] && consumer == [Slot::Current; 2] {
        return State::Live;
    }
    if trial.run != INITIAL.run || source != [Slot::Retired; 2] {
        return State::Hold;
    }
    match consumer {
        [Slot::Current, Slot::Current] => State::Reset(MEMORY),
        [Slot::Retired, Slot::Current] => State::Reset(PLASTICITY),
        [Slot::Retired, Slot::Retired] => State::Closed,
        _ => State::Hold,
    }
}

fn key(run: &str, slot: usize) -> CellScopeV1 {
    let mut scope = scope_of(slot);
    scope.run_id = id(run);
    scope
}

fn slots(
    owner: &MixedRun,
    run: &str,
    active: &str,
    epoch: u64,
) -> Result<[Slot; 2], CellExecutionError> {
    let mut out = [Slot::Other; 2];
    for (i, slot) in SLOTS_USED.into_iter().enumerate() {
        let snapshot = owner.snapshot(&key(run, slot))?;
        if snapshot.source_frontier == d(active)
            && snapshot.writer_epoch == epoch
            && snapshot.checkpoint.is_some()
        {
            out[i] = Slot::Current;
        } else if snapshot.source_frontier == d("retired")
            && snapshot.writer_epoch == 2
            && snapshot.checkpoint.is_none()
        {
            out[i] = Slot::Retired;
        }
    }
    Ok(out)
}

// The old two-slot table remains a reference for this fixture only. All
// actual admission, classification and retirement now use the public link.
fn pins_for(
    specs: &Table,
    slots: &[usize],
    epoch: u64,
    retired_epoch: u64,
) -> Vec<CellFrontierSlotV1> {
    slots
        .iter()
        .map(|&slot| {
            let member = &specs[slot];
            CellFrontierSlotV1 {
                scope: member.scope.clone(),
                definition_digest: checked(member.definition.semantic_digest()),
                generation: member.definition.runtime.generation,
                writer_epoch: epoch,
                retired_epoch,
            }
        })
        .collect()
}

type Link<'a> =
    CellFrontierLinkV1<'a, FileAnchorWitnessStore, Bound, FileAnchorWitnessStore, Bound>;

struct Linked {
    trial: Trial,
    source: MixedRun,
    consumer: MixedRun,
    packet: Vec<u8>,
    producers: Vec<CellFrontierSlotV1>,
    dependents: Vec<CellFrontierSlotV1>,
}

fn projection(trial: Trial, phase: CellFrontierProgressV1) -> State {
    match phase {
        CellFrontierProgressV1::CheckSelection => State::Live,
        CellFrontierProgressV1::Hold => State::Hold,
        CellFrontierProgressV1::Closed => State::Closed,
        CellFrontierProgressV1::ResetNext(scope) => State::Reset(checked(
            SLOTS_USED
                .into_iter()
                .find(|&slot| key(trial.run, slot) == scope)
                .ok_or("scope outside the fixture"),
        )),
    }
}

impl Linked {
    fn load(trial: Trial) -> Self {
        let epoch = if trial.run == INITIAL.run { 1 } else { 3 };
        Self {
            trial,
            source: open("run1", table(false), /*create*/ false),
            consumer: trial.reopen(),
            packet: checked(fs::read(trial.packet())),
            producers: pins_for(&table(false), &SLOTS_USED, epoch, epoch + 1),
            dependents: pins_for(
                &trial.specs(&trial.archived_recipe()),
                &SLOTS_USED,
                /*epoch*/ 1,
                /*retired_epoch*/ 2,
            ),
        }
    }

    fn link(&mut self) -> Result<Link<'_>, CellExecutionError> {
        CellFrontierLinkV1::attach(
            &self.source,
            &mut self.consumer,
            &self.producers,
            &self.dependents,
            d(self.trial.source),
            (self.trial.run == INITIAL.run).then(|| d("retired")),
        )
    }

    fn state(&mut self) -> Result<State, CellExecutionError> {
        let epoch = if self.trial.run == INITIAL.run { 1 } else { 3 };
        let source = slots(&self.source, "run1", self.trial.source, epoch)?;
        let consumer = slots(
            &self.consumer,
            self.trial.run,
            self.trial.source,
            /*epoch*/ 1,
        )?;
        let expected = classify(self.trial, source, consumer);
        let current = projection(self.trial, self.link()?.progress()?);
        assert_eq!(current, expected);
        if current == State::Live
            && !selected(self.trial, &self.packet, &self.source, &self.consumer)?
        {
            return Ok(State::Hold);
        }
        Ok(current)
    }

    fn step(
        &mut self,
        ports: &mut Ports,
        input: CellStepInputV1,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        let trial = self.trial;
        let packet = self.packet.clone();
        let now = input.monotonic_micros + 1;
        self.link()?.step_if_current(
            &CellRoleEncoderV1(&ports.encoders),
            &mut ports.control,
            input,
            || now,
            |source, consumer, _| selected(trial, &packet, source, consumer),
        )
    }

    fn reconcile_one(&mut self) -> Result<State, CellExecutionError> {
        let actual = projection(self.trial, self.link()?.reconcile_one()?);
        assert_eq!(actual, self.state()?);
        Ok(actual)
    }
}

fn selected(
    trial: Trial,
    packet: &[u8],
    source: &MixedRun,
    consumer: &MixedRun,
) -> Result<bool, CellExecutionError> {
    let Some(accepted) = receive(source, &trial.observations(), packet)? else {
        return Ok(false);
    };
    let memory = key(trial.run, MEMORY);
    Ok(consumer.bound_roles().any(|(scope, role)| {
        scope == &memory
            && role.parameter_bundle_digest == accepted.bundle_digest
            && role.generation == accepted.native.generation
            && role.authority == AuthorityPosture::DENY_ALL
    }))
}

fn consume_guarded(trial: Trial) {
    let mut link = Linked::load(trial);
    let mut ports = Ports::new();
    assert_eq!(checked(link.state()), State::Live);
    let next = trial.task("next", /*dt*/ 30);
    observe_trace(&link.consumer, &next, trial.retained);
    let prior = checked(link.consumer.snapshot(&next.scope));
    let used =
        checked(checked(link.step(&mut ports, trial.task("consume", /*dt*/ 60))).ok_or("held"));
    assert_eq!(used.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        prior.checkpoint.as_ref().map(CellCheckpointV1::digest),
        Some(used.checkpoint_before)
    );
    assert_eq!(used.representation.drive_q24, vec![0, trial.retained * Q]);
    let view = checked(link.consumer.witnessed_checkpoint(
        &used.scope,
        &used.operation_id,
        used.semantic_request_digest,
    ));
    assert_eq!(used, view.receipt);
    save(
        &format!("{}.checkpoint", trial.run),
        used.checkpoint_after.as_array(),
    );
    ports.counts(/*trace*/ 1, /*sparse*/ 0);
}

fn history(link: &mut Linked, local_current: bool) {
    let mut ports = Ports::new();
    let trial = link.trial;
    let input = trial.task("consume", /*dt*/ 60);
    let receipt = checked(link.consumer.recover_step(
        &CellRoleEncoderV1(&ports.encoders),
        &mut ports.control,
        input,
        || 500,
    ));
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        checked(fs::read(format!("{}.checkpoint", trial.run))),
        receipt.checkpoint_after.as_array().to_vec()
    );
    assert_eq!(
        receipt.representation.drive_q24,
        vec![0, trial.retained * Q]
    );
    let current = link.consumer.witnessed_checkpoint(
        &receipt.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    );
    if local_current {
        assert_eq!(checked(current).receipt, receipt);
    } else {
        assert_eq!(current, Err(CellExecutionError::CommitConflict));
    }
    ports.counts(/*trace*/ 0, /*sparse*/ 0);
}

fn held(expected: State, local_current: bool) {
    let mut link = Linked::load(INITIAL);
    assert_eq!(checked(link.state()), expected);
    history(&mut link, local_current);
    let mut ports = Ports::new();
    for slot in SLOTS_USED {
        let mut q = step(slot, "gap-request", /*time*/ 400, /*first*/ false);
        q.scope = key(INITIAL.run, slot);
        assert!(checked(link.step(&mut ports, q)).is_none());
    }
    ports.counts(/*trace*/ 0, /*sparse*/ 0);
    if matches!(expected, State::Hold | State::Closed) {
        assert_eq!(checked(link.reconcile_one()), expected);
    }
}

fn finish_one(before: State, after: State) {
    let mut link = Linked::load(INITIAL);
    assert_eq!(checked(link.state()), before);
    assert_eq!(checked(link.reconcile_one()), after);
}

fn seed(trial: Trial, create: bool) {
    let mut source = open("run1", table(false), create);
    if !create {
        reset(&mut source, "run1", REPLACEMENT.source, /*epoch*/ 3);
    }
    trial.propose(&mut source, &mut Ports::new());
    drop(source);
    trial.admit(&mut Ports::new());
}

fn stage(name: &str) {
    match name {
        "seed" => seed(INITIAL, /*create*/ true),
        "consume" => consume_guarded(INITIAL),
        "producer-one" | "producer-two" => {
            let slot = if name == "producer-one" {
                MEMORY
            } else {
                PLASTICITY
            };
            let mut source = open("run1", table(false), /*create*/ false);
            checked(source.reset_at_frontier(
                &key("run1", slot),
                d("retired"),
                /*writer_epoch*/ 2,
            ));
        }
        "partial-source" => held(State::Hold, /*local_current*/ true),
        "gap" => held(State::Reset(MEMORY), /*local_current*/ true),
        "receiver-one" => finish_one(State::Reset(MEMORY), State::Reset(PLASTICITY)),
        "partial-receiver" => held(State::Reset(PLASTICITY), /*local_current*/ false),
        "receiver-two" => finish_one(State::Reset(PLASTICITY), State::Closed),
        "settled" => held(State::Closed, /*local_current*/ false),
        "readmit" => {
            assert_eq!(checked(Linked::load(INITIAL).state()), State::Closed);
            seed(REPLACEMENT, /*create*/ false);
        }
        "reconsume" => consume_guarded(REPLACEMENT),
        "replay" => {
            held(State::Hold, /*local_current*/ false);
            let mut link = Linked::load(REPLACEMENT);
            assert_eq!(checked(link.state()), State::Live);
            history(&mut link, /*local_current*/ true);
        }
        _ => panic!("unknown fixture step"),
    }
}

#[test]
fn consumer_holds_across_the_gap_and_resumes_one_reset_per_reopen() {
    if let Some(name) = std::env::var_os(ENV) {
        let cwd = checked(std::env::current_dir());
        assert!(
            cwd.file_name()
                .is_some_and(|n| n.to_string_lossy().starts_with("hepta-cell-journal-"))
        );
        stage(&checked(name.into_string()));
        return;
    }
    let root = Fixture::new();
    let exe = checked(std::env::current_exe());
    for (name, read_only) in [
        ("seed", false),
        ("consume", false),
        ("producer-one", false),
        ("partial-source", true),
        ("producer-two", false),
        ("gap", true),
        ("receiver-one", false),
        ("partial-receiver", true),
        ("receiver-two", false),
        ("settled", true),
        ("readmit", false),
        ("reconsume", false),
        ("replay", true),
    ] {
        let before = read_only.then(|| image(&root));
        let out = checked(
            Command::new(&exe)
                .current_dir(&root.0)
                .env(ENV, name)
                .args(["--exact", SELECTOR, "--nocapture", "--test-threads=1"])
                .output(),
        );
        assert!(
            out.status.success(),
            "phase {name}: {}",
            String::from_utf8_lossy(&out.stderr)
        );
        assert!(String::from_utf8_lossy(&out.stdout).contains("1 passed; 0 failed; 0 ignored;"));
        if let Some(files) = before {
            assert!(files == image(&root));
        }
        println!("LEARN224 phase={name} read_only={read_only} exit=0 tests=1");
    }
}

#[test]
fn every_mixed_frontier_pair_holds_unless_current_or_explicitly_retiring() {
    let slots = [Slot::Current, Slot::Retired, Slot::Other];
    let pairs = slots
        .into_iter()
        .flat_map(|a| slots.map(|b| [a, b]))
        .collect::<Vec<_>>();
    let mut counts = [0; 4];
    for trial in [INITIAL, REPLACEMENT] {
        for &source in &pairs {
            for &consumer in &pairs {
                let state = classify(trial, source, consumer);
                let live = source
                    .into_iter()
                    .chain(consumer)
                    .all(|s| s == Slot::Current);
                assert_eq!(state == State::Live, live);
                match state {
                    State::Live => counts[0] += 1,
                    State::Hold => counts[1] += 1,
                    State::Reset(slot) => {
                        assert_eq!(trial.run, INITIAL.run);
                        assert_eq!(source, [Slot::Retired; 2]);
                        assert_eq!(consumer[1], Slot::Current);
                        assert_eq!(
                            slot,
                            if consumer[0] == Slot::Current {
                                MEMORY
                            } else {
                                PLASTICITY
                            }
                        );
                        counts[2] += 1;
                    }
                    State::Closed => {
                        assert_eq!(trial.run, INITIAL.run);
                        assert_eq!(source, [Slot::Retired; 2]);
                        assert_eq!(consumer, [Slot::Retired; 2]);
                        counts[3] += 1;
                    }
                }
            }
        }
    }
    assert_eq!(counts, [2, 157, 2, 1]);
}

fn group(run: &str, epoch: u64) -> Table {
    let mut specs = table_for(false, run, None);
    for item in &mut specs {
        item.source_frontier = d("group-frontier");
        item.writer_epoch = epoch;
    }
    specs
}

fn initialize(owner: &mut MixedRun, members: &[usize], run: &str) {
    let mut ports = Ports::new();
    for &slot in members {
        let mut input = step(slot, "start", /*time*/ 10, /*first*/ true);
        input.scope = key(run, slot);
        input.source_frontier = d("group-frontier");
        ports.apply(owner, &input);
    }
}

#[test]
fn configured_groups_resume_in_plan_order_without_changing_an_unlisted_peer() {
    let producer = Fixture::new();
    let receiver = Fixture::new();
    let active = d("group-frontier");
    let target = d("group-retirement");
    let upstream = group("origin", /*epoch*/ 7);
    let downstream = group("dependent", /*epoch*/ 4);
    let a = pins_for(
        &upstream,
        &[2, 3],
        /*epoch*/ 7,
        /*retired_epoch*/ 12,
    );
    let b = pins_for(
        &downstream,
        &[5, 0, 1],
        /*epoch*/ 4,
        /*retired_epoch*/ 9,
    );
    let mut source = checked(open_mixed(&producer, upstream.clone()));
    let mut consumer = checked(open_mixed(&receiver, downstream.clone()));
    initialize(&mut source, &[2, 3], "origin");
    initialize(&mut consumer, &[0, 1, 5, 6], "dependent");
    let unaffected = checked(consumer.snapshot(&key("dependent", /*slot*/ 6)));
    let mut ports = Ports::new();
    let mut input = step(
        /*i*/ 5,
        "pending-use",
        /*time*/ 40,
        /*first*/ false,
    );
    input.scope = b[0].scope.clone();
    input.source_frontier = active;
    {
        let mut link = checked(CellFrontierLinkV1::attach(
            &source,
            &mut consumer,
            &a,
            &b,
            active,
            Some(target),
        ));
        assert_eq!(
            checked(link.progress()),
            CellFrontierProgressV1::CheckSelection
        );
        let mut checked_by_host = false;
        let result = checked(link.step_if_current(
            &CellRoleEncoderV1(&ports.encoders),
            &mut ports.control,
            input.clone(),
            || 41,
            |_, _, query| {
                assert_eq!(query, &input);
                checked_by_host = true;
                Ok(false)
            },
        ));
        assert!(checked_by_host && result.is_none());
        ports.counts(/*trace*/ 0, /*sparse*/ 0);
    }
    for slot in &a {
        checked(source.reset_at_frontier(&slot.scope, target, slot.retired_epoch));
    }
    let mut disabled = checked(CellFrontierLinkV1::attach(
        &source,
        &mut consumer,
        &a,
        &b,
        active,
        None,
    ));
    assert_eq!(
        checked(disabled.reconcile_one()),
        CellFrontierProgressV1::Hold
    );
    drop(source);
    drop(consumer);

    for (i, member) in b.iter().enumerate() {
        let source = checked(open_mixed(&producer, upstream.clone()));
        let mut consumer = checked(open_mixed(&receiver, downstream.clone()));
        let mut link = checked(CellFrontierLinkV1::attach(
            &source,
            &mut consumer,
            &a,
            &b,
            active,
            Some(target),
        ));
        assert_eq!(
            checked(link.progress()),
            CellFrontierProgressV1::ResetNext(member.scope.clone())
        );
        let expected = b.get(i + 1).map_or(CellFrontierProgressV1::Closed, |next| {
            CellFrontierProgressV1::ResetNext(next.scope.clone())
        });
        assert_eq!(checked(link.reconcile_one()), expected);
        let reset = checked(consumer.snapshot(&member.scope));
        assert_eq!(reset.writer_epoch, member.retired_epoch);
        assert_eq!(reset.source_frontier, target);
        assert!(reset.checkpoint.is_none());
        assert_eq!(checked(consumer.snapshot(&unaffected.scope)), unaffected);
    }
    let source = checked(open_mixed(&producer, upstream));
    let mut consumer = checked(open_mixed(&receiver, downstream));
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut consumer,
        &a,
        &b,
        active,
        Some(target),
    ));
    assert_eq!(
        checked(link.reconcile_one()),
        CellFrontierProgressV1::Closed
    );
    assert!(
        checked(link.step_if_current(
            &CellRoleEncoderV1(&ports.encoders),
            &mut ports.control,
            input,
            || 41,
            |_, _, _| panic!("selection called after retirement"),
        ))
        .is_none()
    );
    ports.counts(/*trace*/ 0, /*sparse*/ 0);
}

#[test]
fn only_the_pinned_generation_and_order_allow_reconciliation() {
    let producer = Fixture::new();
    let receiver = Fixture::new();
    let active = d("group-frontier");
    let target = d("group-retirement");
    let upstream = group("parent", /*epoch*/ 4);
    let downstream = group("child", /*epoch*/ 7);
    let a = pins_for(&upstream, &[2], /*epoch*/ 4, /*retired_epoch*/ 5);
    let b = pins_for(
        &downstream,
        &[1, 6],
        /*epoch*/ 7,
        /*retired_epoch*/ 8,
    );
    let mut source = checked(open_mixed(&producer, upstream));
    let mut consumer = checked(open_mixed(&receiver, downstream));
    initialize(&mut source, &[2], "parent");
    initialize(&mut consumer, &[1, 6], "child");
    let mut other = b.clone();
    other[1].generation = checked(Generation::new(/*value*/ 2));
    assert!(matches!(
        CellFrontierLinkV1::attach(&source, &mut consumer, &a, &other, active, Some(target)),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    checked(source.reset_at_frontier(&a[0].scope, target, a[0].retired_epoch));
    // A different plan has already retired the second member. Do not infer
    // permission to fill the hole by changing the first.
    checked(consumer.reset_at_frontier(&b[1].scope, target, b[1].retired_epoch));
    let before = checked(consumer.snapshot(&b[0].scope));
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut consumer,
        &a,
        &b,
        active,
        Some(target),
    ));
    assert_eq!(checked(link.reconcile_one()), CellFrontierProgressV1::Hold);
    assert_eq!(checked(consumer.snapshot(&b[0].scope)), before);
}
