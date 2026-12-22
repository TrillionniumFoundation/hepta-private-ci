//! Per-thread test transport faults. The ordinary binary calls the linked ABI directly.
use std::cell::Cell;

use codex_utils_hia_native::NativeAbiError;

#[derive(Clone, Copy, Debug)]
pub(crate) enum Fault {
    Reject,
    Length,
    Schema,
    Echo,
    Reserved,
    Tail,
    UnknownStatus,
    Division,
    Journal,
    Amplification,
    Abstain,
    Count,
    Index,
    Duplicate,
    Arithmetic,
}

thread_local! {
    static FAULT: Cell<Option<Fault>> = const { Cell::new(None) };
    static CALLS: Cell<usize> = const { Cell::new(0) };
}

pub(crate) fn with_fault<T>(fault: Fault, action: impl FnOnce() -> T) -> T {
    struct Restore(Option<Fault>);
    impl Drop for Restore {
        fn drop(&mut self) {
            FAULT.with(|current| current.set(self.0));
        }
    }
    let _restore = Restore(FAULT.with(|current| current.replace(Some(fault))));
    action()
}

pub(crate) fn calls() -> usize {
    CALLS.with(Cell::get)
}

pub(crate) fn invoke(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    let fault = FAULT.with(Cell::get);
    if matches!(fault, Some(Fault::Reject)) {
        return Err(NativeAbiError::InvalidRequest);
    }
    CALLS.with(|calls| calls.set(calls.get() + 1));
    let mut written = codex_utils_hia_native::neuron_output_plan(source, output, workspace)?;
    let prefix = 64 + source.len();
    let write = |bytes: &mut [u8], index: usize, value: u64| {
        bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
    };
    match fault {
        None => {}
        Some(Fault::Reject) => unreachable!(),
        Some(Fault::Length) => written -= 1,
        Some(Fault::Schema) => write(output, /*index*/ 0, /*value*/ 2),
        Some(Fault::Echo) => output[64 + 24] ^= 1,
        Some(Fault::Reserved) => write(output, /*index*/ 7, /*value*/ 1),
        Some(Fault::Tail) => output[written as usize] = 0,
        Some(Fault::Journal) => write(output, /*index*/ 2, /*value*/ 0),
        Some(Fault::Amplification) => write(output, /*index*/ 3, u64::from(u32::MAX) + 1),
        Some(Fault::Abstain) => write(output, /*index*/ 4, /*value*/ 2),
        Some(Fault::Count) => write(output, /*index*/ 5, /*value*/ 257),
        Some(Fault::Index) => write(output, prefix / 8, /*value*/ 256),
        Some(Fault::Duplicate) => {
            write(output, /*index*/ 5, /*value*/ 2);
            write(output, prefix / 8, /*value*/ 0);
            write(output, prefix / 8 + 1, /*value*/ 0);
            written = (prefix + 16) as u32;
        }
        Some(Fault::UnknownStatus | Fault::Division | Fault::Arithmetic) => {
            let status = match fault {
                Some(Fault::Arithmetic) => 1,
                Some(Fault::Division) => 2,
                _ => 3,
            };
            write(output, /*index*/ 1, status);
            for index in 2..6 {
                write(output, index, /*value*/ 0);
            }
            output[prefix..].fill(0xa5);
            written = prefix as u32;
        }
    }
    Ok(written)
}
