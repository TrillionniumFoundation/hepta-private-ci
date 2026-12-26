//! Test-only accounting for the unchanged default program reader.
//! A thread-local RAII scope distinguishes program bytes from manifest reads.

use super::PROGRAM_READ_BYTES;

thread_local! {
    static DEFAULT_PROGRAM_READER: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

pub(crate) struct DefaultProgramReadScope {
    previous: bool,
}

pub(crate) fn trace_default_program_read() -> DefaultProgramReadScope {
    DefaultProgramReadScope {
        previous: DEFAULT_PROGRAM_READER.with(|active| active.replace(/*val*/ true)),
    }
}

impl Drop for DefaultProgramReadScope {
    fn drop(&mut self) {
        DEFAULT_PROGRAM_READER.with(|active| active.set(self.previous));
    }
}

pub(crate) fn observe_default_program_read(bytes: u64) {
    if DEFAULT_PROGRAM_READER.with(std::cell::Cell::get) {
        PROGRAM_READ_BYTES.with(|total| total.set(total.get().saturating_add(bytes)));
    }
}
