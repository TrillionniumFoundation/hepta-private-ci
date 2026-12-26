//! Durable recovery support for integration targets that reopen their original ledger.
#![allow(
    clippy::unwrap_used,
    reason = "integration assertions and fixture setup must fail the test immediately"
)]

use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessFrontier;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;

use super::ledger_support::Fixture;
use super::ledger_support::activated_trust;
use super::ledger_support::binding;

impl Fixture {
    pub(super) fn recover_writer(
        &self,
        limit: usize,
        frontier: LedgerWitnessFrontier,
    ) -> LedgerWriter {
        let ledger = DurableLedger::recover(
            self.file("ledger"),
            binding(),
            limit,
            LedgerRecovery::Acknowledged(frontier.anchor),
        )
        .unwrap();
        let witness = LedgerWitnessStore::recover(self.file("witness"), binding()).unwrap();
        LedgerWriter::from_durable(
            ledger,
            witness,
            activated_trust(),
            &self.directory(),
            &self.directory(),
        )
        .unwrap()
    }
}
