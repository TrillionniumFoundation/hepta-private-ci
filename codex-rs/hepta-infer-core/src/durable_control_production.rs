//! Production WAL admission retains the opened file and its parent directory.
//! Pathname checks never replace the existing writer lease or authorize an effect.

use super::DurableInferenceControl;
use super::Error;
use std::path::Path;

#[cfg(not(unix))]
impl DurableInferenceControl {
    /// Other platforms retain the general-purpose APIs, but have no audited
    /// owner-private directory admission for this production entry point.
    pub fn open_production(_path: impl AsRef<Path>, _capacity: usize) -> Result<Self, Error> {
        Err(Error::InvalidIdentity(
            "production WAL durability is unverified on this platform",
        ))
    }

    /// Production metrics admission follows the same platform contract.
    pub fn open_production_with_metrics(
        path: impl AsRef<Path>,
        capacity: usize,
        _metrics_capacity: usize,
        _metrics_group_size: usize,
        _metrics_flush_interval_ms: u64,
    ) -> Result<Self, Error> {
        Self::open_production(path, capacity)
    }
}

#[cfg(unix)]
pub(super) use unix::ProductionJournalOwner;
#[cfg(unix)]
pub(super) use unix::ProductionMetricsOwner;

#[cfg(unix)]
mod unix {
    use super::DurableInferenceControl;
    use super::Error;
    use super::Path;
    use codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1;
    use rustix::fs::AtFlags;
    use rustix::fs::FileType;
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use rustix::fs::Stat;
    use rustix::fs::fstat;
    use rustix::fs::open;
    use rustix::fs::openat;
    use rustix::fs::statat;
    use rustix::process::geteuid;
    use std::ffi::OsString;
    use std::fs::File;
    use std::path::Component;
    use std::path::PathBuf;
    use std::sync::Arc;

    #[derive(Debug)]
    pub(in super::super) struct ProductionJournalOwner {
        directory: File,
        directory_path: PathBuf,
        name: OsString,
    }

    #[derive(Debug)]
    pub(in super::super) struct ProductionMetricsOwner {
        owner: ProductionJournalOwner,
        file: File,
    }

    impl ProductionMetricsOwner {
        pub(in super::super) fn validate(&self) -> Result<(), Error> {
            self.owner.validate(&self.file)
        }
    }

    impl DurableInferenceControl {
        /// Open a private, unaliased WAL beneath a preprovisioned Unix directory.
        /// Every path component is opened without following symlinks. Replay and
        /// appends use the retained descriptor; mutations recheck its named owner.
        /// This entry point grants no path-replacement or dispatch authority.
        pub fn open_production(path: impl AsRef<Path>, capacity: usize) -> Result<Self, Error> {
            if capacity == 0 || capacity > super::super::MAX_RECORDS {
                return Err(Error::CapacityExceeded);
            }
            let path = path.as_ref();
            let (file, owner) = open_owned_file(path, /*allow_create*/ true)?;
            let mut control = Self::replay_file(file, path, capacity, /*owns_path*/ false)?;
            owner.validate(&control.file)?;
            owner.directory.sync_all()?;
            control.production_owner = Some(owner);
            Ok(control)
        }

        /// Open both owned journals before admitting production readiness.
        /// Existing WAL history requires existing nonempty metrics history;
        /// neither journal path supplies dispatch or replay authority.
        pub fn open_production_with_metrics(
            path: impl AsRef<Path>,
            capacity: usize,
            metrics_capacity: usize,
            metrics_group_size: usize,
            metrics_flush_interval_ms: u64,
        ) -> Result<Self, Error> {
            let path = path.as_ref();
            let mut control = Self::open_production(path, capacity)?;
            let recovering = control.file.metadata()?.len() != 0;
            let mut name = path
                .file_name()
                .ok_or(Error::InvalidIdentity("production WAL filename missing"))?
                .to_os_string();
            name.push(".metrics");
            let metrics_path = path.with_file_name(name);
            let (file, owner) = open_owned_file(&metrics_path, /*allow_create*/ !recovering)?;
            if recovering && file.metadata()?.len() == 0 {
                return Err(Error::InvalidIdentity(
                    "existing production WAL cannot recover against empty metrics history",
                ));
            }
            let retained_file = file.try_clone()?;
            let sink = Arc::new(
                DurablePhaseMetricSinkV1::open_file(
                    file,
                    metrics_capacity,
                    metrics_group_size,
                    metrics_flush_interval_ms,
                )
                .map_err(|error| Error::from(std::io::Error::other(error)))?,
            );
            let metrics_owner = ProductionMetricsOwner {
                owner,
                file: retained_file,
            };
            metrics_owner.validate()?;
            if recovering && metrics_owner.file.metadata()?.len() == 0 {
                return Err(Error::InvalidIdentity(
                    "existing production WAL lost metrics history before writer admission",
                ));
            }
            metrics_owner.file.sync_all()?;
            metrics_owner.owner.directory.sync_all()?;
            if let Some(owner) = &control.production_owner {
                owner.validate(&control.file)?;
                owner.directory.sync_all()?;
            }
            control = control.with_metrics_sink(sink);
            control.bind_production_metrics_owner(metrics_owner);
            if !control.flush_production_metrics() {
                return Err(Error::InvalidIdentity(
                    "production metrics ownership or durable flush is unavailable",
                ));
            }
            Ok(control)
        }
    }

    fn open_owned_file(
        path: &Path,
        allow_create: bool,
    ) -> Result<(File, ProductionJournalOwner), Error> {
        if !path.is_absolute() || path.components().any(|part| part == Component::ParentDir) {
            return Err(Error::InvalidIdentity("unsafe production WAL path"));
        }
        let name = path
            .file_name()
            .ok_or(Error::InvalidIdentity("production WAL filename missing"))?;
        let directory_path = path
            .parent()
            .ok_or(Error::InvalidIdentity("production WAL parent missing"))?;
        let directory = open_directory(directory_path)?;
        validate_directory(&fstat(&directory).map_err(io_error)?)?;
        let mut flags = OFlags::RDWR
            | OFlags::APPEND
            | OFlags::CLOEXEC
            | OFlags::NOFOLLOW
            | OFlags::NONBLOCK
            | OFlags::NOCTTY;
        match statat(&directory, name, AtFlags::SYMLINK_NOFOLLOW) {
            Ok(stat) => validate_file(&stat)?,
            Err(rustix::io::Errno::NOENT) if allow_create => {
                flags |= OFlags::CREATE | OFlags::EXCL;
            }
            Err(rustix::io::Errno::NOENT) => {
                return Err(Error::from(std::io::Error::new(
                    std::io::ErrorKind::NotFound,
                    "existing production WAL has no metrics history",
                )));
            }
            Err(error) => return Err(io_error(error)),
        }
        let file =
            File::from(openat(&directory, name, flags, Mode::RUSR | Mode::WUSR).map_err(io_error)?);
        let owner = ProductionJournalOwner {
            directory,
            directory_path: directory_path.to_path_buf(),
            name: name.to_os_string(),
        };
        owner.validate(&file)?;
        Ok((file, owner))
    }

    impl ProductionJournalOwner {
        pub(in super::super) fn validate(&self, file: &File) -> Result<(), Error> {
            let retained_directory = fstat(&self.directory).map_err(io_error)?;
            validate_directory(&retained_directory)?;
            let named_directory = open_directory(&self.directory_path)?;
            let named_directory = fstat(&named_directory).map_err(io_error)?;
            if !same_inode(&retained_directory, &named_directory) {
                return Err(Error::InvalidIdentity("production WAL directory changed"));
            }
            let actual = fstat(file).map_err(io_error)?;
            let named =
                statat(&self.directory, &self.name, AtFlags::SYMLINK_NOFOLLOW).map_err(io_error)?;
            validate_file(&actual)?;
            validate_file(&named)?;
            if !same_inode(&actual, &named) {
                return Err(Error::InvalidIdentity("production WAL file changed"));
            }
            Ok(())
        }
    }

    fn open_directory(path: &Path) -> Result<File, Error> {
        let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
        let mut directory = File::from(open("/", flags, Mode::empty()).map_err(io_error)?);
        for component in path.components() {
            match component {
                Component::RootDir => {}
                Component::Normal(name) => {
                    directory = File::from(
                        openat(&directory, name, flags, Mode::empty()).map_err(io_error)?,
                    );
                }
                Component::Prefix(_) | Component::CurDir | Component::ParentDir => {
                    return Err(Error::InvalidIdentity("unsafe production WAL directory"));
                }
            }
        }
        Ok(directory)
    }

    fn validate_directory(stat: &Stat) -> Result<(), Error> {
        if FileType::from_raw_mode(stat.st_mode) != FileType::Directory
            || stat.st_uid != geteuid().as_raw()
            || stat.st_mode & 0o022 != 0
        {
            return Err(Error::InvalidIdentity("unsafe production WAL directory"));
        }
        Ok(())
    }

    fn validate_file(stat: &Stat) -> Result<(), Error> {
        if FileType::from_raw_mode(stat.st_mode) != FileType::RegularFile
            || stat.st_uid != geteuid().as_raw()
            || stat.st_mode & 0o077 != 0
            || stat.st_nlink != 1
        {
            return Err(Error::InvalidIdentity("unsafe production WAL file"));
        }
        Ok(())
    }

    fn same_inode(first: &Stat, second: &Stat) -> bool {
        first.st_dev == second.st_dev && first.st_ino == second.st_ino
    }

    fn io_error(error: rustix::io::Errno) -> Error {
        Error::from(std::io::Error::from(error))
    }
}
