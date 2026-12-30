use crate::SharedTerminalCellError;
use codex_hepta_memory::SharedExperienceUseV1;

/// Preserve the fixed-time library API while native callers sample the existing
/// Agentd clock after asynchronous I/O and immediately before each owner check.
#[derive(Clone, Copy)]
pub(crate) enum SharedTerminalClockV1 {
    Fixed(u64),
    NativeMilliseconds,
}

impl SharedTerminalClockV1 {
    pub(crate) fn now(self) -> Result<u64, SharedTerminalCellError> {
        match self {
            Self::Fixed(now) => Ok(now),
            Self::NativeMilliseconds => crate::authbus_ingress::now_ms()
                .map_err(|_| SharedTerminalCellError::Binding("native clock unavailable")),
        }
    }

    /// Native ledger time is Unix milliseconds; fixed library times may be
    /// logical fixture coordinates. Memory still performs its own current read
    /// for both modes. This additional check cannot discover new revocations.
    pub(crate) fn revalidate_source_time_window(
        self,
        source: &SharedExperienceUseV1,
        now: u64,
    ) -> Result<(), SharedTerminalCellError> {
        match self {
            Self::Fixed(_) => Ok(()),
            Self::NativeMilliseconds => {
                let seconds = i64::try_from(now / 1_000)
                    .map_err(|_| SharedTerminalCellError::Binding("native Replay Unix seconds"))?;
                source.revalidate_time_window(seconds)?;
                Ok(())
            }
        }
    }
}
