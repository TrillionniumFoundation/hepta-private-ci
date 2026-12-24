//! Actual live publication and original namespace boundaries for the pre-read
//! admission identity. These reuse the real SQLite/issuer/consumer setup.

use super::ReaderCheck;
use super::consume_reader_case;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_authority_reader_rejects_withdrawn_initial_publication() {
    consume_reader_case(false, false, ReaderCheck::WithdrawPublication).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_authority_reader_rejects_record_namespace_drift() {
    consume_reader_case(false, false, ReaderCheck::WrongNamespace).await;
}
