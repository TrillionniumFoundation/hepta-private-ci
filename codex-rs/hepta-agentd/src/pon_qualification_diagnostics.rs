//! Test-feature-only monotonic phase timestamps; never print packet/grant data.

use std::fmt::Arguments;
use std::sync::OnceLock;
use std::time::Instant;

pub(crate) fn event(message: Arguments<'_>) {
    static STARTED: OnceLock<Instant> = OnceLock::new();
    let elapsed = STARTED.get_or_init(Instant::now).elapsed().as_millis();
    eprintln!("PON_PHASE elapsed_ms={elapsed} {message}");
}
