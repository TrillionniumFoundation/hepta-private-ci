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

// The coordinator retains both owners throughout admission and dispatch.
// Its only recovery cursor is the current state of their witnessed journals.
struct Linked {
    trial: Trial,
    source: MixedRun,
    consumer: MixedRun,
    packet: Vec<u8>,
}

impl Linked {
    fn load(trial: Trial) -> Self {
        Self {
            trial,
            source: open("run1", table(false), /*create*/ false),
            consumer: trial.reopen(),
            packet: checked(fs::read(trial.packet())),
        }
    }

    fn state(&self) -> Result<State, CellExecutionError> {
        let epoch = if self.trial.run == INITIAL.run { 1 } else { 3 };
        let source = slots(&self.source, "run1", self.trial.source, epoch)?;
        let consumer = slots(
            &self.consumer,
            self.trial.run,
            self.trial.source,
            /*epoch*/ 1,
        )?;
        let stage = classify(self.trial, source, consumer);
        if stage != State::Live {
            return Ok(stage);
        }

        // Frontier equality alone does not validate a selection. Recompute
        // the exact proposal against BOTH still-current source receipts.
        let Some(accepted) = receive(&self.source, &self.trial.observations(), &self.packet)?
        else {
            return Ok(State::Hold);
        };
        let memory = key(self.trial.run, MEMORY);
        let matches = self.consumer.bound_roles().any(|(scope, role)| {
            scope == &memory
                && role.parameter_bundle_digest == accepted.bundle_digest
                && role.generation == accepted.native.generation
                && role.authority == AuthorityPosture::DENY_ALL
        });
        Ok(if matches { State::Live } else { State::Hold })
    }

    // None means withheld before execution. Do not turn a gap into a
    // model result, an externally authorized rejection or a credit.
    fn step(
        &mut self,
        ports: &mut Ports,
        input: CellStepInputV1,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        if !SLOTS_USED
            .into_iter()
            .any(|slot| key(self.trial.run, slot) == input.scope)
        {
            return Err(CellExecutionError::ScopeMismatch);
        }
        if input.source_frontier != d(self.trial.source) {
            return Err(CellExecutionError::StaleSource);
        }
        if self.state()? != State::Live {
            return Ok(None);
        }
        let now = input.monotonic_micros + 1;
        self.consumer
            .step(
                &CellRoleEncoderV1(&ports.encoders),
                &mut ports.control,
                input,
                || now,
            )
            .map(Some)
    }

    fn reconcile_one(&mut self) -> Result<State, CellExecutionError> {
        let state = self.state()?;
        let State::Reset(slot) = state else {
            return Ok(state);
        };
        self.consumer.reset_at_frontier(
            &key(self.trial.run, slot),
            d("retired"),
            /*writer_epoch*/ 2,
        )?;
        self.state()
    }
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
