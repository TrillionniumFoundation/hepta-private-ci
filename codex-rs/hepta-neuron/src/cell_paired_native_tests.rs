//! Real subprocess restarts. With the explicit test peer, the actual borrowed
//! buffer HIA results (and both temporal checks) must cross process boundaries.
use super::*;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::net::Shutdown;
use std::os::unix::net::UnixStream;
use std::time::Duration;

#[path = "cell_paired_forecast_tests.rs"]
mod forecast;

#[path = "cell_outside_series_tests.rs"]
mod outside;

const CASE: &str = "cell_journal::tests::temporal::paired::native::four_process_pair";
const PHASE: &str = "HEPTA_TEST_PAIR_PHASE";
const PEER: &str = "HEPTA_TEST_PAIR_SOCKET";
const LIBRARY: &str = "508781d3dd892742fe79e1890b3615e3b58ed4e849cf283d48802ec2c451bee7";

const LIVE: &str = "40e462a0df50ac53f7e460115363e6f9d1cdc54856f406f4d2f56ba51451a820";
const EDIT: &str = "HEPTA_TEST_PAIR_EDIT";

struct Port {
    peer: Option<UnixStream>,
    local: LiteralPort,
    calls: usize,
    steps: usize,
}

impl Port {
    fn open(phase: u8) -> Self {
        let peer = std::env::var_os(PEER).map(|address| {
            let mut stream = checked(UnixStream::connect(address));
            let limit = Some(Duration::from_secs(12));
            checked(stream.set_write_timeout(limit));
            checked(stream.set_read_timeout(limit));
            checked(stream.write_all(&[phase]));
            stream
        });
        Self {
            peer,
            local: LiteralPort::default(),
            calls: 0,
            steps: 0,
        }
    }

    fn step(&mut self, old: i64, drive: i64) -> i64 {
        self.steps += 1;
        let expected = (old + drive) / 2;
        let Some(peer) = &mut self.peer else {
            return expected;
        };
        checked(peer.write_all(b"T"));
        for value in [old, drive, 10, 10] {
            checked(peer.write_all(&value.to_le_bytes()));
        }
        let mut result = [0; 8];
        checked(peer.read_exact(&mut result));
        let actual = i64::from_le_bytes(result);
        assert_eq!(actual, expected);
        actual
    }

    fn finish(self, phase: u8) {
        assert_eq!(
            (self.calls, self.steps),
            [(5, 0), (4, 2), (15, 0), (0, 0)][usize::from(phase)]
        );
        if let Some(mut stream) = self.peer {
            assert_eq!(self.local.calls, 0);
            checked(stream.write_all(b"D"));
            checked(stream.shutdown(Shutdown::Write));
            let mut ack = [0];
            checked(stream.read_exact(&mut ack));
            assert_eq!(ack, *b"Y");
        } else {
            assert_eq!(self.local.calls, self.calls);
        }
    }
}

impl CellMemNativePortV1 for Port {
    fn library_digest(&self) -> Digest32 {
        if self.peer.is_some() {
            match std::env::var(EDIT) {
                Ok(choice) if choice == "live" => checked(LIVE.parse()),
                Err(std::env::VarError::NotPresent) => checked(LIBRARY.parse()),
                _ => panic!("unknown register"),
            }
        } else {
            self.local.library_digest()
        }
    }

    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> Result<CellMemNativeReturnV1, CellExecutionError> {
        self.calls += 1;
        let Some(peer) = &mut self.peer else {
            return self.local.transition(source, command);
        };
        checked(peer.write_all(b"M"));
        checked(peer.write_all(source));
        checked(peer.write_all(command));
        let mut status = [0; 4];
        let mut output = vec![0; 88];
        checked(peer.read_exact(&mut status));
        checked(peer.read_exact(&mut output));
        Ok(CellMemNativeReturnV1 {
            status: u32::from_le_bytes(status),
            output,
        })
    }
}

fn open_image(library: Digest32) -> Result<Journal, CellExecutionError> {
    let file = |name: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(name),
        )
    };
    let mut mem = mem_spec();
    mem.definition.library_digest = library;
    let witness = checked(FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope {
            scope_digest: d("paired"),
            objective_digest: d("read-then-write"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 64,
    ));
    Journal::open_temporal_memory(
        file("state"),
        witness,
        binding::bound_spec(),
        mem,
        /*max_records*/ 64,
    )
}

fn persist(path: &str, bytes: &[u8]) {
    let mut file = checked(File::create_new(path));
    checked(file.write_all(bytes));
    checked(file.sync_all());
    checked(checked(File::open(".")).sync_all());
}

fn operation(owner: &mut Journal, port: &mut Port, action: CellMemActionV1, name: &str) {
    let snapshot = checked(owner.mem_snapshot(&mem_spec().scope));
    let input = CellMemStepInputV1 {
        operation_id: id(name),
        macro_sequence: snapshot.checkpoint.macro_sequence() + 1,
        snapshot,
        action,
    };
    let CellMemStepEntryV1::Ready(prepared) = checked(owner.prepare_mem(input)) else {
        panic!("duplicate native operation");
    };
    let token = checked(owner.admit_mem(*prepared));
    let proposal = checked(run_cell_mem(token, port));
    let material = checked(owner.seal_mem_result(&proposal));
    persist(name, material.as_bytes());
}

fn readback(owner: &mut Journal, name: &str) -> CellMemReceiptV1 {
    let saved = checked(CellMemResultMaterialV1::decode(&checked(std::fs::read(
        name,
    ))));
    let receipt = checked(owner.commit_mem_readback(&saved));
    let before = owner.head;
    assert_eq!(checked(owner.commit_mem_readback(&saved)), receipt);
    assert_eq!(owner.head, before);
    assert_eq!(receipt.operation_id, id(name));
    receipt
}

fn observe(owner: &Journal, name: &str, mem: &CellMemReceiptV1) -> CellTemporalMemObservationV1 {
    let request = Digest32::from_array(checked(checked(std::fs::read(name)).try_into()));
    let seen = checked(owner.witnessed_temporal_mem_pair(
        checked(owner.head.ok_or("head")),
        &id(name),
        request,
        &mem.operation_id,
        mem.operation_digest,
    ));
    checked(owner.require_temporal_mem_current(&seen));
    seen
}

fn values(mem: &CellMemReceiptV1) -> [Option<i32>; 2] {
    checked(mem.after.checkpoint.registers()).map(|reg| reg.present.then_some(reg.value_q24))
}

fn run_phase(phase: u8) {
    let mut port = Port::open(phase);
    let mut owner = checked(open_image(port.library_digest()));
    let mut model = RecordedModel::default();
    let q = 1_i32 << 24;
    match phase {
        0 => {
            let result = binding::initialize(&mut owner, &mut model);
            assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
            persist("first-trace", result.semantic_request_digest.as_array());
            operation(&mut owner, &mut port, CellMemActionV1::Write(6 * q), "six");
        }
        1 => {
            let first = readback(&mut owner, "six");
            let seen = observe(&owner, "first-trace", &first);
            let old = checked(
                seen.trace
                    .partition_snapshot
                    .checkpoint
                    .as_ref()
                    .ok_or("state"),
            )
            .trace_q24();
            let latest = checked(values(&first)[1].ok_or("latest"));
            let slot = CellTemporalMemSlotV1::Latest;
            let mut input = request("next-trace", /*time*/ 20, /*observation*/ 0);
            input.observation = checked(owner.temporal_mem_observation(&seen, slot));
            persist("next-observation", &input.observation);
            let projected = [
                port.step(old[0], i64::from(latest)),
                port.step(old[1], old[0]),
            ];
            let mut clock = 19;
            let inferred = checked(owner.infer_temporal_mem_with_clock(
                &seen,
                slot,
                input,
                &mut model,
                || {
                    clock += 1;
                    clock
                },
            ));
            let proposed = checked(decide_cell(inferred, /*now_micros*/ 23));
            let result = checked(commit_cell_step(
                &mut owner, proposed, /*now_micros*/ 24,
            ));
            assert_eq!(model.features, vec![vec![i64::from(latest), old[0]]]);
            assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
            persist("next-trace", result.semantic_request_digest.as_array());
            assert_eq!(
                owner.require_temporal_mem_current(&seen),
                Err(CellExecutionError::CommitConflict)
            );
            let trace = checked(
                checked(owner.snapshot(&trace_spec().scope))
                    .checkpoint
                    .ok_or("new trace"),
            );
            assert_eq!(trace.trace_q24(), &projected);
            assert_eq!(projected, [5 * Q, 2 * Q]);
            operation(
                &mut owner,
                &mut port,
                CellMemActionV1::Write(checked(i32::try_from(projected[0]))),
                "five",
            );
        }
        2 => {
            let second = readback(&mut owner, "five");
            let seen = observe(&owner, "next-trace", &second);
            assert_eq!(values(&second), [Some(6 * q), Some(5 * q)]);
            forecast::consume_second(&mut owner, &mut model, &seen);
            for (name, action, expected) in [
                ("zero", CellMemActionV1::Write(0), [Some(6 * q), Some(0)]),
                ("held", CellMemActionV1::Hold, [Some(6 * q), Some(0)]),
                ("cleared", CellMemActionV1::Reset, [None, None]),
                (
                    "lower",
                    CellMemActionV1::Write(-8 * q),
                    [Some(-8 * q), Some(-8 * q)],
                ),
            ] {
                operation(&mut owner, &mut port, action, name);
                assert_eq!(values(&readback(&mut owner, name)), expected);
            }
            assert_eq!(
                owner.require_temporal_mem_current(&seen),
                Err(CellExecutionError::CommitConflict)
            );
        }
        3 => {
            let head = owner.head;
            let last = readback(&mut owner, "lower");
            let end = observe(&owner, "third-trace", &last);
            assert_eq!(
                forecast::preview(&mut owner).as_array().as_slice(),
                checked(std::fs::read("preview")).as_slice()
            );
            assert_eq!(values(&last), [Some(-8 * q), Some(-8 * q)]);
            assert_eq!(last.after.revision, 6);
            let mut original_request =
                request("next-trace", /*time*/ 20, /*observation*/ 0);
            original_request.observation = checked(std::fs::read("next-observation"));
            let evidence = checked(
                owner.witnessed_temporal_mem_use(&original_request, CellTemporalMemSlotV1::Latest),
            );
            assert_eq!(evidence.source.memory.receipt.operation_id, id("six"));
            assert_eq!(
                evidence.source.trace.receipt.operation_id,
                id("first-trace")
            );
            assert_eq!(
                evidence.admission.model_request.feature_vector_q24,
                vec![6 * Q, 4 * Q]
            );
            let mut latest = request("third-trace", /*time*/ 30, /*observation*/ 0);
            latest.observation = checked(std::fs::read("third-observation"));
            let successor =
                checked(owner.witnessed_temporal_mem_use(&latest, CellTemporalMemSlotV1::Latest));
            assert_eq!(evidence.receipt, successor.source.trace.receipt);
            assert_eq!(successor.receipt, end.trace.receipt);
            assert_eq!(Some(evidence.observed_at), head);
            let lineage = checked(owner.witnessed_temporal_mem_uses(&[(
                &original_request,
                CellTemporalMemSlotV1::Latest,
            )]));
            assert_eq!(lineage[0].evidence, evidence);
            assert_eq!(lineage[0].write, readback(&mut owner, "six"));
            assert_eq!(
                lineage[0].write_anchor,
                evidence.source.trace.shared_frame_anchor
            );
            assert!(lineage[0].commit_anchor.sequence > evidence.admission_anchor.sequence);
            assert!(lineage[0].commit_anchor.sequence < evidence.observed_at.sequence);
            let CellStepEntryV1::Replayed(replayed) = checked(enter_cell_step(
                &binding::bound_spec().definition,
                &owner,
                &CellTemporalMemEncoderV1,
                original_request,
                /*now_micros*/ 25,
            )) else {
                panic!("old read should still be bound to its original receipt");
            };
            assert_eq!(*replayed, evidence.receipt);
            let original = readback(&mut owner, "six");
            assert_eq!(values(&original), [Some(6 * q), Some(6 * q)]);
            checked(owner.require_temporal_mem_current(&end));
            assert_eq!(owner.head, head);
        }
        _ => panic!("phase"),
    }
    assert_eq!(model.calls, usize::from(phase < 3));
    assert_eq!(
        checked(owner.pending_mem(&mem_spec().scope)).is_some(),
        phase < 2
    );
    if phase == 3 {
        let head = owner.head;
        drop(owner);
        let original = port.library_digest();
        let other = if original == checked(LIVE.parse()) {
            LIBRARY
        } else {
            LIVE
        };
        let state = checked(std::fs::read("state"));
        let witness = checked(std::fs::read("witness"));
        assert!(matches!(
            open_image(checked(other.parse())),
            Err(CellExecutionError::JournalCorrupt)
        ));
        assert_eq!(checked(std::fs::read("state")), state);
        assert_eq!(checked(std::fs::read("witness")), witness);
        assert_eq!(checked(open_image(original)).head, head);
    }
    port.finish(phase);
    persist(&format!("complete-{phase}"), b"ok");
}

#[test]
fn four_process_pair() {
    if let Ok(phase) = std::env::var(PHASE) {
        run_phase(checked(phase.parse()));
        return;
    }
    let fixture = Fixture::new();
    for phase in 0..4 {
        let status = checked(
            std::process::Command::new(checked(std::env::current_exe()))
                .current_dir(&fixture.0)
                .env(PHASE, phase.to_string())
                .args(["--exact", CASE])
                .status(),
        );
        assert!(status.success());
        assert_eq!(
            checked(std::fs::read(fixture.0.join(format!("complete-{phase}")))),
            b"ok"
        );
    }
}
