//! Authored ledger-return mechanics only, not a Memory/source admission fixture.
use super::*;

impl<'a> ReadoutDecisionSourceEntryV1<'a> {
    pub(crate) fn for_authored_ledger_mechanism(writer:&'a mut LedgerWriter,now:u64) -> Result<Self> {
        let predecessor=writer.snapshot()?.head_digest;Ok(Self {writer,now,predecessor})
    }
}
