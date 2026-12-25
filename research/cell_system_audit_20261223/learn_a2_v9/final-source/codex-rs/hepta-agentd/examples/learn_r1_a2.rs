//! Isolated HAR research entry on the published R1 path; no production provider installation.
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/canonical.rs"]
mod canonical;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/cell.rs"]
mod cell;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/clock.rs"]
mod clock;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/contract.rs"]
mod contract;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/driver.rs"]
mod driver;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/features.rs"]
mod features;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/files.rs"]
mod files;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/head.rs"]
mod head;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/issuer.rs"]
mod issuer;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/ledger.rs"]
mod ledger;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/ordinary.rs"]
mod ordinary;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/owned.rs"]
mod owned;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/publication.rs"]
mod publication;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/publication_wire.rs"]
mod publication_wire;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/receipts.rs"]
mod receipts;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/scorer.rs"]
mod scorer;
#[cfg(target_os = "linux")]
#[path = "learn_r1_a2/train.rs"]
mod train;
#[cfg(target_os = "linux")]
fn main() -> anyhow::Result<()> {
    driver::run()
}
#[cfg(not(target_os = "linux"))]
fn main() {
    eprintln!("A2 requires the declared Linux clock, Unix issuer and original Reader runtime");
    std::process::exit(2);
}
