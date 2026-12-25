//! Test-only synchronous peer. The fixture and journal stay with the Rust host.
use crate::CellExecutionError;
use crate::CellTemporalForecastNativeV1;
use codex_hepta_types::Digest32;
use std::io::Read;
use std::io::Write;
use std::os::unix::net::UnixStream;
use std::time::Duration;

pub(crate) struct CreditPeer {
    channel: UnixStream,
    image: Digest32,
}

impl CreditPeer {
    pub(crate) fn open(scenario: u8) -> Result<Option<Self>, std::io::Error> {
        let Some(path) = std::env::var_os("HEPTA_TEST_FORECAST_PEER") else {
            return Ok(None);
        };
        Self::from_channel(UnixStream::connect(path)?, scenario).map(Some)
    }

    pub(crate) fn from_channel(
        mut channel: UnixStream,
        scenario: u8,
    ) -> Result<Self, std::io::Error> {
        let limit = Some(Duration::from_secs(15));
        channel.set_write_timeout(limit)?;
        channel.set_read_timeout(limit)?;
        channel.write_all(&[scenario])?;
        let mut image = [0; 32];
        channel.read_exact(&mut image)?;
        Ok(Self {
            channel,
            image: Digest32::from_array(image),
        })
    }

    fn exchange(&mut self, source: &[u8], output: &mut [u8; 80]) -> Result<u64, std::io::Error> {
        let mut status = [0; 8];
        self.channel
            .write_all(&(source.len() as u64).to_le_bytes())?;
        self.channel.write_all(source)?;
        self.channel.read_exact(&mut status)?;
        self.channel.read_exact(output)?;
        Ok(u64::from_le_bytes(status))
    }
}

impl CellTemporalForecastNativeV1 for CreditPeer {
    fn library_digest(&self) -> Digest32 {
        self.image
    }
    fn invoke(&mut self, source: &[u8], output: &mut [u8; 80]) -> Result<u64, CellExecutionError> {
        self.exchange(source, output)
            .map_err(|_| CellExecutionError::OwnerUnavailable)
    }
}
