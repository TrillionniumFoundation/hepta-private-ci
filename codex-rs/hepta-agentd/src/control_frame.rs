//! One bounded logical newline frame, with an explicit per-connection cap.
//! Allocator capacity rounding is not an exact RSS guarantee.

use std::io;
use std::io::Write;

use serde::Serialize;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncRead;
use tokio::io::AsyncReadExt;
use tokio::io::BufReader;

use crate::AgentdError;

pub(crate) async fn read_frame(
    reader: impl AsyncRead + Unpin,
    maximum: u64,
) -> Result<Vec<u8>, AgentdError> {
    let read_limit = maximum
        .checked_add(1)
        .ok_or_else(|| AgentdError::Protocol("control frame bound overflow".to_string()))?;
    let mut reader = BufReader::new(reader).take(read_limit);
    let mut frame = Vec::new();
    let count = reader.read_until(b'\n', &mut frame).await?;
    if count == 0 || count as u64 > maximum || !frame.ends_with(b"\n") {
        return Err(AgentdError::Protocol(
            "agentd control request must be one bounded newline JSON frame".to_string(),
        ));
    }
    Ok(frame)
}

pub(crate) fn encode_frame(value: &impl Serialize, maximum: u64) -> Result<Vec<u8>, AgentdError> {
    let limit = usize::try_from(maximum)
        .map_err(|_| AgentdError::Protocol("control frame bound overflow".to_string()))?;
    let mut writer = BoundedWriter {
        bytes: Vec::new(),
        limit,
    };
    serde_json::to_writer(&mut writer, value)?;
    writer.write_all(b"\n")?;
    Ok(writer.bytes)
}

struct BoundedWriter {
    bytes: Vec<u8>,
    limit: usize,
}

impl Write for BoundedWriter {
    fn write(&mut self, value: &[u8]) -> io::Result<usize> {
        if value.len() > self.limit.saturating_sub(self.bytes.len()) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "agentd request exceeded frame bound",
            ));
        }
        self.bytes.extend_from_slice(value);
        Ok(value.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[cfg(test)]
#[path = "control_frame_tests.rs"]
mod tests;
