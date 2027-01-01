//! Optional test evidence retention after all scientific/state assertions.
//! Only files owned by the supplied test fixtures are read. No environment is
//! changed, and neither retries nor a second run may overwrite an earlier case.
use super::Fixture;
use super::checked;
use super::retained;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

fn write_new(path: &Path, bytes: &[u8]) {
    let mut file = checked(
        std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path),
    );
    checked(file.write_all(bytes));
    checked(file.sync_all());
}

pub(super) fn save(case: &str, fixtures: &[(&str, &Fixture)], observations: &str) {
    let Some(directory) = std::env::var_os("HCSN_PHASE_HIA_EVIDENCE_DIR") else {
        return;
    };
    let base = PathBuf::from(directory);
    checked(std::fs::create_dir_all(&base));
    let case_directory = base.join(format!("{case}-{}", std::process::id()));
    // create_dir, not create_dir_all: an existing case is an explicit failure.
    checked(std::fs::create_dir(&case_directory));
    for (label, fixture) in fixtures {
        let (journal, witness) = retained(fixture);
        write_new(&case_directory.join(format!("{label}.journal")), &journal);
        write_new(&case_directory.join(format!("{label}.witness")), &witness);
    }
    write_new(
        &case_directory.join("snapshots_receipts.debug.txt"),
        observations.as_bytes(),
    );
    println!("HIA_PHASE_EVIDENCE {}", case_directory.display());
}
