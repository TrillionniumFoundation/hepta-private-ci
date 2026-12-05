//! Executable, non-authorizing reference model retained from the historical
//! Supervisor Cell Split contract. This module is compiled only for tests.
//! It is not a production execution port and is never installed at startup.
//!
//! The historical route-before-fence order is preserved solely as reference
//! behavior. Production requires independently authenticated real owners;
//! the current Agentd seam has no execution port installed at startup.
//! This retained file/descriptor qualification is limited to Unix hosts.
//! The original CanonicalOwnerRequired guard and DENY_ALL receipts are retained.


use std::error::Error as StdError;
use std::fmt;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

const JOURNAL_MAGIC: &str = "HEPTA-CELL-SPLIT-V1";
const JOURNAL_SCHEMA_VERSION: u16 = 1;
const MAX_JOURNAL_BYTES: u64 = 8 * 1024 * 1024;
const MAX_RECORD_BYTES: usize = 32 * 1024;
const MAX_ARTIFACT_BYTES: usize = 64 * 1024 * 1024;
const MAX_STATE_SNAPSHOT_BYTES: usize = 8 * 1024 * 1024;

include!("cell_split_reference/contracts.rs");
include!("cell_split_reference/artifact_cas.rs");
include!("cell_split_reference/ports.rs");
include!("cell_split_reference/journal_read.rs");
include!("cell_split_reference/ledger.rs");
include!("cell_split_reference/owner.rs");

#[cfg(test)]
#[path = "cell_split_reference_tests.rs"]
mod tests;
