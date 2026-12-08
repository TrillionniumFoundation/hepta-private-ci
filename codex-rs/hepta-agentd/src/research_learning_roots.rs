//! Live namespace identity checks around descriptor-relative authority work.
//! Detection fences this opened namespace; no trust reset or root reissue.
use super::*;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

pub(crate) struct Roots {
    data: (u64, u64, u32),
    custody: (u64, u64, u32),
    unavailable: AtomicBool,
    paths: ResearchLearningPathsV1,
    data_file: File,
    custody_file: File,
}
impl Roots {
    pub(super) fn new(
        paths: &ResearchLearningPathsV1,
        data: &File,
        custody: &File,
    ) -> Result<Self> {
        let d = data.metadata()?;
        let c = custody.metadata()?;
        let value = Self {
            data: (d.dev(), d.ino(), d.uid()),
            custody: (c.dev(), c.ino(), c.uid()),
            unavailable: AtomicBool::new(false),
            paths: paths.clone(),
            data_file: data.try_clone()?,
            custody_file: custody.try_clone()?,
        };
        value.current()?;
        Ok(value)
    }
    pub(crate) fn current(&self) -> Result<()> {
        if self.unavailable.load(Ordering::Acquire) {
            return Err("research namespace is fenced after root uncertainty; explicit original reopen required".into());
        }
        let result: Result<()> = (|| {
            for (path, file, expected) in [
                (&self.paths.data_directory, &self.data_file, self.data),
                (&self.paths.custody_directory, &self.custody_file, self.custody),
            ] {
                for metadata in [std::fs::symlink_metadata(path)?, file.metadata()?] {
                    if !metadata.is_dir()
                        || metadata.file_type().is_symlink()
                        || metadata.permissions().mode() & 0o077 != 0
                        || (metadata.dev(), metadata.ino(), metadata.uid()) != expected
                    {
                        return Err("original research namespace root was replaced or its private custody changed".into());
                    }
                }
            }
            Ok(())
        })();
        if result.is_err() {
            self.unavailable.store(true, Ordering::Release);
        }
        result
    }
}
