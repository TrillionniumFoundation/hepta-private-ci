use crate::SharedTerminalCellError;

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
}
