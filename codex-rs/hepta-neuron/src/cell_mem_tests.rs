use crate::cell_mem::*;
use crate::cell_mem_native::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
use crate::cell_test_support::scope;
use pretty_assertions::assert_eq;

pub(crate) fn mem_definition() -> CellMemDefinitionV1 {
    CellMemDefinitionV1 {
        cell_id: id("cell"),
        library_digest: d("mem-library"),
        generations: [7, 9],
    }
}

pub(crate) fn mem_input(state: CellMemPairStateV1, action: CellMemActionV1) -> CellMemStepInputV1 {
    CellMemStepInputV1 {
        operation_id: id("mem-operation"),
        macro_sequence: state.macro_sequence + 1,
        action,
        snapshot: CellMemSnapshotV1 {
            scope: scope("mem"),
            definition_digest: checked(mem_definition().semantic_digest()),
            source_frontier: d("mem-frontier"),
            writer_epoch: 1,
            revision: state.macro_revision,
            checkpoint: state,
        },
    }
}

/// Literal byte fixture, not evidence of actual HIA execution.
#[derive(Default)]
pub(crate) struct LiteralPort {
    pub(crate) calls: usize,
    pub(crate) corrupt_byte: Option<usize>,
    pub(crate) fail_at: Option<usize>,
}

impl CellMemNativePortV1 for LiteralPort {
    fn library_digest(&self) -> codex_hepta_types::Digest32 {
        d("mem-library")
    }

    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> Result<CellMemNativeReturnV1, crate::CellExecutionError> {
        self.calls += 1;
        if self.fail_at == Some(self.calls) {
            return Err(crate::CellExecutionError::OwnerUnavailable);
        }
        let get = |raw: &[u8], offset: usize| {
            u64::from_le_bytes(checked(raw[offset..offset + 8].try_into()))
        };
        let mut state = *source;
        let mut output = vec![0; 88];
        match get(command, 8) {
            1 => {
                state[48..56].copy_from_slice(&1_u64.to_le_bytes());
                state[64..].copy_from_slice(&command[64..]);
            }
            2 => {}
            3 => {
                output[..8].copy_from_slice(&source[48..56]);
                output[8..16].copy_from_slice(&source[24..32]);
                output[84..].copy_from_slice(&source[64..]);
            }
            4 => {
                state[24..32].copy_from_slice(&(get(source, 24) + 1).to_le_bytes());
                state[48..56].fill(0);
                state[64..].fill(0);
            }
            _ => panic!("unexpected fixture command"),
        }
        state[32..40].copy_from_slice(&(get(source, 32) + 1).to_le_bytes());
        state[40..48].copy_from_slice(&command[40..48]);
        output[16..84].copy_from_slice(&state);
        if let Some(index) = self.corrupt_byte {
            output[index] ^= 1;
        }
        Ok(CellMemNativeReturnV1 { status: 88, output })
    }
}

#[test]
fn mem_pair_preserves_first_and_latest_including_valid_zero() {
    let definition = mem_definition();
    let mut state = checked(CellMemPairStateV1::initial(&definition));
    let mut native = LiteralPort::default();
    let cases = [
        (CellMemActionV1::Hold, [0, 0], false, 2),
        (CellMemActionV1::Write(0), [0, 0], true, 5),
        (CellMemActionV1::Write(-LIMIT), [0, -LIMIT], true, 4),
        (CellMemActionV1::Hold, [0, -LIMIT], true, 2),
        (CellMemActionV1::Reset, [0, 0], false, 4),
        (CellMemActionV1::Write(LIMIT), [LIMIT, LIMIT], true, 5),
    ];
    for (action, values, present, calls) in cases {
        let before = native.calls;
        let prepared = CellMemPreparedV1 {
            definition: definition.clone(),
            input: mem_input(state, action),
        };
        let proposal = checked(run_cell_mem(CellMemAdmittedV1(prepared), &mut native));
        state = proposal.checkpoint;
        assert_eq!(native.calls - before, calls);
        let registers = checked(state.registers());
        assert_eq!(
            registers.map(|r| (r.value_q24, r.present)),
            values.map(|v| (v, present))
        );
        assert_eq!(
            checked(CellMemPairStateV1::decode(&state.encode(), &definition)),
            state
        );
    }
}

#[test]
fn mem_decode_checks_every_initial_frame_byte_and_unknown_version() {
    let definition = mem_definition();
    let initial = checked(CellMemPairStateV1::initial(&definition)).encode();
    for index in 0..initial.len() {
        let mut bad = initial;
        bad[index] ^= 1;
        assert!(
            CellMemPairStateV1::decode(&bad, &definition).is_err(),
            "byte {index}"
        );
    }
    assert!(CellMemPairStateV1::decode(&initial[..159], &definition).is_err());
    let mut extended = initial.to_vec();
    extended.push(0);
    assert!(CellMemPairStateV1::decode(&extended, &definition).is_err());
}

#[test]
fn mem_rejects_every_changed_return_byte_without_manufacturing_a_proposal() {
    let definition = mem_definition();
    for index in 0..88 {
        let state = checked(CellMemPairStateV1::initial(&definition));
        let prepared = CellMemPreparedV1 {
            definition: definition.clone(),
            input: mem_input(state, CellMemActionV1::Hold),
        };
        let mut native = LiteralPort {
            corrupt_byte: Some(index),
            ..LiteralPort::default()
        };
        assert!(matches!(
            run_cell_mem(CellMemAdmittedV1(prepared), &mut native),
            Err(crate::CellExecutionError::StateTransitionRejected)
        ));
        assert_eq!(native.calls, 1);
    }
}

#[test]
fn mem_checks_later_microstep_counter_exhaustion_before_any_call() {
    let definition = mem_definition();
    let macros = (MAX - 1) / 3;
    let state = CellMemPairStateV1 {
        macro_revision: macros,
        macro_sequence: macros,
        frames: [
            encode_register(CellMemRegisterV1 {
                generation: 7,
                memory_epoch: 1,
                revision: macros + 1,
                request_sequence: macros + 1,
                present: true,
                value_q24: 0,
            }),
            encode_register(CellMemRegisterV1 {
                generation: 9,
                memory_epoch: macros + 1,
                revision: 3 * macros,
                request_sequence: 3 * macros,
                present: true,
                value_q24: 1,
            }),
        ],
    };
    checked(state.validate(&definition));
    let prepared = CellMemPreparedV1 {
        definition,
        input: mem_input(state, CellMemActionV1::Write(3)),
    };
    let mut native = LiteralPort::default();
    assert!(matches!(
        run_cell_mem(CellMemAdmittedV1(prepared), &mut native),
        Err(crate::CellExecutionError::StateTransitionRejected)
    ));
    assert_eq!(native.calls, 0);
}

#[test]
fn mem_rejects_wrong_library_status_and_output_shapes() {
    struct FaultPort {
        inner: LiteralPort,
        fault: usize,
    }
    impl CellMemNativePortV1 for FaultPort {
        fn library_digest(&self) -> codex_hepta_types::Digest32 {
            if self.fault == 0 {
                d("different-library")
            } else {
                self.inner.library_digest()
            }
        }
        fn transition(
            &mut self,
            source: &[u8; 68],
            command: &[u8; 68],
        ) -> Result<CellMemNativeReturnV1, crate::CellExecutionError> {
            let mut result = self.inner.transition(source, command)?;
            match self.fault {
                1 => result.status = 0xFFFF_FFFD,
                2 => {
                    result.output.pop();
                }
                3 => result.output.push(0),
                _ => panic!("wrong-library call reached native fixture"),
            }
            Ok(result)
        }
    }
    for fault in 0..4 {
        let definition = mem_definition();
        let state = checked(CellMemPairStateV1::initial(&definition));
        let prepared = CellMemPreparedV1 {
            definition,
            input: mem_input(state, CellMemActionV1::Hold),
        };
        let mut port = FaultPort {
            inner: LiteralPort::default(),
            fault,
        };
        let error = run_cell_mem(CellMemAdmittedV1(prepared), &mut port).err();
        assert_eq!(
            error,
            Some(if fault == 0 {
                crate::CellExecutionError::ModelBindingMismatch
            } else {
                crate::CellExecutionError::StateTransitionRejected
            })
        );
        assert_eq!(port.inner.calls, usize::from(fault != 0));
    }
}
