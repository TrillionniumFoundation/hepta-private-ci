//! Original owner I/O for downstream qualification fixtures.
//! Absent from default product builds; no independent handle is reopened.

use super::LedgerBackend;
use super::LedgerWriter;

impl LedgerWriter {
    /// Copy physical ledger/witness bytes while retaining both exclusive locks.
    ///
    /// The caller exclusively borrows the writer. The existing descriptor reader
    /// restores each file position, including when its read fails. Poisoned bytes
    /// remain observable as fault evidence; this is not a validated ledger view.
    #[doc(hidden)]
    pub fn durable_bytes_for_qualification(&mut self) -> std::io::Result<(Vec<u8>, Vec<u8>)> {
        match &self.backend {
            LedgerBackend::Durable(ledger) => {
                Ok((ledger.bytes_for_test()?, self.witness.bytes_for_test()?))
            }
            LedgerBackend::Segmented(_) => Err(std::io::Error::new(
                std::io::ErrorKind::Unsupported,
                "single-file qualification owner required",
            )),
        }
    }

    /// Reproduce a real truncated witness without opening a competing handle.
    /// The next original append must detect the changed physical length.
    #[doc(hidden)]
    pub fn truncate_witness_for_qualification(&mut self, length: u64) -> std::io::Result<()> {
        self.witness.truncate_for_qualification(length)
    }
}
