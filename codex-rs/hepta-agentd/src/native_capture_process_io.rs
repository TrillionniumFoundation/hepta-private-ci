//! The frame length is bounded before allocation or deserialization.

use codex_uds::UnixStream;
use serde::Serialize;
use serde::de::DeserializeOwned;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

use crate::AgentdError;
use crate::native_capture_process_wire::MAX_NATIVE_CAPTURE_PROCESS_FRAME_BYTES;

pub(super) async fn read<T: DeserializeOwned>(stream: &mut UnixStream) -> Result<T, AgentdError> {
    let length = usize::try_from(stream.read_u32().await?)
        .map_err(|_| AgentdError::Protocol("native capture frame length".into()))?;
    if length == 0 || length > MAX_NATIVE_CAPTURE_PROCESS_FRAME_BYTES {
        return Err(AgentdError::Protocol("native capture frame bound".into()));
    }
    let mut bytes = vec![0; length];
    stream.read_exact(&mut bytes).await?;
    Ok(serde_json::from_slice(&bytes)?)
}

pub(super) async fn write<T: Serialize>(
    stream: &mut UnixStream,
    value: &T,
) -> Result<(), AgentdError> {
    let bytes = serde_json::to_vec(value)?;
    if bytes.is_empty() || bytes.len() > MAX_NATIVE_CAPTURE_PROCESS_FRAME_BYTES {
        return Err(AgentdError::Protocol("native capture frame bound".into()));
    }
    stream.write_u32(bytes.len() as u32).await?;
    stream.write_all(&bytes).await?;
    stream.flush().await?;
    Ok(())
}
