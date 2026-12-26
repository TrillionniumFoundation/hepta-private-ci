//! Windows reads use the existing retained-handle private-state policy.
//!
//! That policy rejects reparse ancestry, unsafe owner/DACLs, multiple links and
//! nonlocal/non-NTFS recovery sources. The child is opened without write/delete
//! sharing, and its exact handle and directory are revalidated around the read.

use super::BrowserRevocationFeedError;
use super::MAX_FEED_BYTES;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::private_state_directory_snapshot;
use codex_utils_path::read_private_state_child;
use std::fs::File;
use std::path::PathBuf;

pub(super) struct Source {
    directory: File,
    name: String,
}

impl Source {
    pub(super) fn open(path: PathBuf) -> Result<Self, BrowserRevocationFeedError> {
        if !path.is_absolute() {
            return Err(BrowserRevocationFeedError::Invalid(
                "feed path must be absolute",
            ));
        }
        let name = path
            .file_name()
            .and_then(|name| name.to_str())
            .ok_or(BrowserRevocationFeedError::Invalid(
                "feed requires a literal Unicode file name",
            ))?
            .to_owned();
        let parent = path.parent().ok_or(BrowserRevocationFeedError::Invalid(
            "feed requires a parent",
        ))?;
        let directory = open_existing_private_state_directory(parent)?;
        private_state_directory_snapshot(&directory)?;
        Ok(Self { directory, name })
    }

    pub(super) fn read(&self) -> Result<Vec<u8>, BrowserRevocationFeedError> {
        // The helper validates this exact read handle before and after reading,
        // and uses take(length + 1) with length <= MAX_FEED_BYTES.
        let (_file, bytes) = read_private_state_child(&self.directory, &self.name, MAX_FEED_BYTES)?;
        if bytes.is_empty() {
            return Err(BrowserRevocationFeedError::Invalid(
                "feed must not be empty",
            ));
        }
        Ok(bytes)
    }
}
