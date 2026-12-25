//! Preserve the admitted writable roots' logical aliases in a private bwrap view.
//!
//! Only directory names and literal symlinks are synthesized here. Data is still
//! mounted once at its canonical writable root by the caller.
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::collections::VecDeque;
use std::ffi::OsString;
use std::fs;
use std::io;
use std::path::Path;
use std::path::PathBuf;

#[derive(Debug, Default)]
pub(crate) struct WritableRootAliases {
    links: BTreeMap<PathBuf, PathBuf>,
    directories: BTreeSet<PathBuf>,
    canonical_roots: BTreeMap<PathBuf, PathBuf>,
}

impl WritableRootAliases {
    pub(crate) fn discover(roots: &[PathBuf]) -> io::Result<Self> {
        let mut plan = Self::default();
        for root in roots {
            let expected = fs::canonicalize(root)?;
            let mut links = BTreeMap::new();
            let mut directories = BTreeSet::new();
            let mut virtual_component = None;
            let actual = resolve_path(root, |component| {
                if component.starts_with("/dev") || component.starts_with("/proc") {
                    virtual_component.get_or_insert_with(|| component.to_path_buf());
                }
                let metadata = fs::symlink_metadata(component)?;
                if metadata.file_type().is_symlink() {
                    let target = fs::read_link(component)?;
                    if let Some(previous) = links.insert(component.to_path_buf(), target.clone())
                        && previous != target
                    {
                        return Err(changed_path(component));
                    }
                    Ok(Some(target))
                } else {
                    if metadata.is_dir() {
                        directories.insert(component.to_path_buf());
                    }
                    Ok(None)
                }
            })?;
            if actual != expected {
                return Err(changed_path(root));
            }
            if !links.is_empty() {
                // These mounts are reconstructed later and may resolve names
                // differently in the new PID namespace. A host snapshot cannot
                // establish the identity or immutability of their aliases.
                if let Some(component) = virtual_component {
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidInput,
                        format!(
                            "cannot preserve writable alias {} through reconstructed virtual root {}",
                            root.display(),
                            component.display()
                        ),
                    ));
                }
                for (path, target) in links {
                    if let Some(previous) = plan.links.insert(path.clone(), target.clone())
                        && previous != target
                    {
                        return Err(changed_path(&path));
                    }
                }
                plan.directories.extend(directories);
            }
            plan.canonical_roots.insert(root.clone(), expected);
        }
        if !plan.is_empty() {
            // A repeated data bind can erase a previous alias's masks. A
            // changed ancestor relationship can also reorder a narrower
            // write relative to another alias's read or deny carveout.
            // Preserve the existing ordering only when both namespaces have
            // the same root topology.
            for (root, target) in &plan.canonical_roots {
                if target == Path::new("/") {
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidInput,
                        "cannot preserve a private-root alias for a writable filesystem root",
                    ));
                }
                for (other_root, other_target) in &plan.canonical_roots {
                    if root < other_root
                        && (target == other_target
                            || root.starts_with(other_root) != target.starts_with(other_target)
                            || other_root.starts_with(root) != other_target.starts_with(target))
                    {
                        return Err(io::Error::new(
                            io::ErrorKind::InvalidInput,
                            format!(
                                "writable aliases require canonical permission reconciliation: {} and {}",
                                root.display(),
                                other_root.display()
                            ),
                        ));
                    }
                }
            }
        }
        plan.verify()?;
        Ok(plan)
    }

    pub(crate) fn is_empty(&self) -> bool {
        self.links.is_empty()
    }

    pub(crate) fn canonical_root(&self, root: &Path) -> Option<&Path> {
        self.canonical_roots.get(root).map(PathBuf::as_path)
    }

    /// Resolve only the links admitted by this plan. In particular, an
    /// unrelated mutable link in a protected subpath must not be canonicalized.
    pub(crate) fn resolve(&self, path: &Path) -> io::Result<PathBuf> {
        resolve_path(path, |component| Ok(self.links.get(component).cloned()))
    }

    pub(crate) fn requires_traversal_of(&self, anchor: &Path) -> bool {
        self.links.keys().any(|path| path.starts_with(anchor))
            || self.directories.iter().any(|path| path.starts_with(anchor))
    }

    /// Call only while anchor is a fresh private tmpfs. Parent directories
    /// precede links, including intermediate directories required by a raw
    /// relative target such as existing/../real. No host path is created.
    pub(crate) fn append_synthetic_args(
        &self,
        args: &mut Vec<String>,
        anchor: &Path,
    ) -> io::Result<()> {
        if self.is_empty() {
            return Ok(());
        }
        let mut directories: Vec<&Path> = self
            .directories
            .iter()
            .map(PathBuf::as_path)
            .filter(|path| *path != anchor && path.starts_with(anchor))
            .collect();
        directories.sort_by_key(|path| path.components().count());
        for directory in directories {
            args.push("--dir".to_string());
            args.push(path_argument(directory)?);
        }
        for (path, target) in &self.links {
            if path != anchor && path.starts_with(anchor) {
                args.push("--symlink".to_string());
                args.push(path_argument(target)?);
                args.push(path_argument(path)?);
            }
        }
        Ok(())
    }

    /// Keep all mount arguments bound to the observed links and canonical
    /// roots. This rejects changes detected during argument construction; it
    /// does not claim an atomic filesystem snapshot.
    pub(crate) fn verify(&self) -> io::Result<()> {
        for (path, target) in &self.links {
            if fs::read_link(path)? != *target {
                return Err(changed_path(path));
            }
        }
        for (root, target) in &self.canonical_roots {
            if fs::canonicalize(root)? != *target {
                return Err(changed_path(root));
            }
        }
        Ok(())
    }
}

fn path_argument(path: &Path) -> io::Result<String> {
    path.to_str().map(str::to_owned).ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "writable alias cannot be represented by the bwrap UTF-8 argument interface",
        )
    })
}

fn changed_path(path: &Path) -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        format!(
            "writable alias changed during sandbox construction: {}",
            path.display()
        ),
    )
}

fn resolve_path(
    path: &Path,
    mut link_target: impl FnMut(&Path) -> io::Result<Option<PathBuf>>,
) -> io::Result<PathBuf> {
    if !path.is_absolute() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "writable alias resolution requires an absolute path",
        ));
    }
    let mut remaining: VecDeque<OsString> = path
        .components()
        .map(|component| component.as_os_str().to_owned())
        .collect();
    let mut resolved = PathBuf::from("/");
    let mut followed = 0;
    while let Some(component) = remaining.pop_front() {
        if component == "/" {
            resolved = PathBuf::from("/");
        } else if component == "." {
            continue;
        } else if component == ".." {
            resolved.pop();
            if resolved.as_os_str().is_empty() {
                resolved.push("/");
            }
        } else {
            resolved.push(component);
            if let Some(target) = link_target(&resolved)? {
                followed += 1;
                if followed > 40 {
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidData,
                        "writable alias resolution exceeded 40 symbolic links",
                    ));
                }
                resolved.pop();
                for target_component in target.components().rev() {
                    remaining.push_front(target_component.as_os_str().to_owned());
                }
            }
        }
    }
    Ok(resolved)
}
