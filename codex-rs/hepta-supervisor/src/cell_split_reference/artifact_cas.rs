/// A create-only, content-addressed artifact store used by the split owner.
/// Existing bytes are accepted only after they are read back and rehashed.
#[derive(Clone, Debug)]
pub struct FileCellSplitArtifactCasV1 {
    root: PathBuf,
}

impl FileCellSplitArtifactCasV1 {
    /// Open a CAS below a host-designated root. The root is canonicalized once
    /// and each object name is a digest, so no caller path is interpreted.
    pub fn open(root: impl AsRef<Path>) -> Result<Self, CellSplitExecutionErrorV1> {
        fs::create_dir_all(root.as_ref())?;
        let root = fs::canonicalize(root)?;
        if !root.metadata()?.is_dir() {
            return Err(CellSplitExecutionErrorV1::Io(io::ErrorKind::NotADirectory));
        }
        Ok(Self { root })
    }

    /// Store and sync one artifact. A retry against an existing object is
    /// idempotent only when exact bytes and length still match.
    pub fn put(
        &self,
        plan: &CellSplitPlanV1,
        bytes: &[u8],
    ) -> Result<CellSplitArtifactCasReceiptV1, CellSplitExecutionErrorV1> {
        plan.validate()?;
        if bytes.len() > MAX_ARTIFACT_BYTES {
            return Err(CellSplitExecutionErrorV1::ArtifactTooLarge);
        }
        if Digest32::of_bytes(bytes) != plan.artifact_digest {
            return Err(CellSplitExecutionErrorV1::ArtifactDigestMismatch);
        }
        let path = self.root.join(plan.artifact_digest.to_string());
        let temporary = self.root.join(format!(
            ".{}.{}.tmp",
            plan.artifact_digest, plan.operation_id
        ));
        match fs::symlink_metadata(&path) {
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                // The final digest name is occupied by this process only
                // after an atomic create-only link. A crash during the write therefore
                // cannot leave a partial object at the CAS name.
                self.install_new_artifact(&path, &temporary, bytes, plan)?;
            }
            Ok(_) => {
                // `create_new` treats an existing symlink as an occupied
                // name. Never follow that symlink on the idempotent retry
                // path: a mutable CAS directory must not redirect a
                // content-addressed read to an arbitrary host file.
                let (mut file, existing) = read_existing_cas_object(&path)?;
                if existing != bytes {
                    return Err(CellSplitExecutionErrorV1::ArtifactDigestMismatch);
                }
                // A receipt for an existing object is still a receipt for a
                // durable object. Syncing here makes retries explicit even
                // if another process created the object.
                file.sync_all()?;
                self.root_file()?.sync_all()?;
            }
            Err(error) => return Err(error.into()),
        }
        Ok(CellSplitArtifactCasReceiptV1 {
            operation_id: plan.operation_id.clone(),
            artifact_digest: plan.artifact_digest,
            bytes_len: bytes.len() as u64,
            cas_path_digest: Digest32::of_bytes(path.to_string_lossy().as_bytes()),
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    /// Read an already durable artifact by the digest bound in `plan`.
    /// Recovery uses this when a process stopped after the CAS write but
    /// before it could append the `ArtifactDurable` ledger frame and therefore
    /// no longer has the original artifact bytes in memory.
    pub fn get(&self, plan: &CellSplitPlanV1) -> Result<Vec<u8>, CellSplitExecutionErrorV1> {
        plan.validate()?;
        let path = self.root.join(plan.artifact_digest.to_string());
        let metadata = fs::symlink_metadata(&path)?;
        if !metadata.file_type().is_file() {
            return Err(CellSplitExecutionErrorV1::Io(io::ErrorKind::InvalidData));
        }
        if metadata.len() > MAX_ARTIFACT_BYTES as u64 {
            return Err(CellSplitExecutionErrorV1::ArtifactTooLarge);
        }
        let mut file = open_existing_cas_object(&path)?;
        let mut bytes = Vec::with_capacity(metadata.len() as usize);
        (&mut file)
            .take((MAX_ARTIFACT_BYTES as u64).saturating_add(1))
            .read_to_end(&mut bytes)?;
        if bytes.len() > MAX_ARTIFACT_BYTES {
            return Err(CellSplitExecutionErrorV1::ArtifactTooLarge);
        }
        if Digest32::of_bytes(&bytes) != plan.artifact_digest {
            return Err(CellSplitExecutionErrorV1::ArtifactDigestMismatch);
        }
        file.sync_all()?;
        Ok(bytes)
    }

    fn root_file(&self) -> Result<File, CellSplitExecutionErrorV1> {
        OpenOptions::new()
            .read(true)
            .open(&self.root)
            .map_err(CellSplitExecutionErrorV1::from)
    }

    fn install_new_artifact(
        &self,
        path: &Path,
        temporary: &Path,
        bytes: &[u8],
        _plan: &CellSplitPlanV1,
    ) -> Result<(), CellSplitExecutionErrorV1> {
        // The operation ledger lock makes the deterministic staging name safe
        // for one operation. A bounded retry also handles a stale staging file
        // left by a process that crashed before rename.
        for _ in 0..2 {
            match OpenOptions::new()
                .create_new(true)
                .read(true)
                .write(true)
                .open(temporary)
            {
                Ok(mut file) => {
                    if let Err(error) = file.write_all(bytes).and_then(|()| file.sync_all()) {
                        drop(file);
                        let _ = fs::remove_file(temporary);
                        return Err(error.into());
                    }
                    drop(file);
                    // Persist the staging directory entry before exposing it
                    // under the final content-addressed name without replacing an existing object.
                    self.root_file()?.sync_all()?;
                    match fs::hard_link(temporary, path) {
                        Ok(()) => {
                            fs::remove_file(temporary)?;
                            self.root_file()?.sync_all()?;
                            return Ok(());
                        }
                        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
                            let _ = fs::remove_file(temporary);
                            let (mut existing_file, existing) = read_existing_cas_object(path)?;
                            if existing != bytes {
                                return Err(CellSplitExecutionErrorV1::ArtifactDigestMismatch);
                            }
                            existing_file.sync_all()?;
                            self.root_file()?.sync_all()?;
                            return Ok(());
                        }
                        Err(error) => {
                            let _ = fs::remove_file(temporary);
                            return Err(error.into());
                        }
                    }
                }
                Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
                    match read_existing_cas_object(temporary) {
                        Ok((mut temporary_file, existing)) if existing == bytes => {
                            temporary_file.sync_all()?;
                            drop(temporary_file);
                            match fs::hard_link(temporary, path) {
                                Ok(()) => {
                                    fs::remove_file(temporary)?;
                                    self.root_file()?.sync_all()?;
                                    return Ok(());
                                }
                                Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
                                    let _ = fs::remove_file(temporary);
                                    let (mut existing_file, existing) =
                                        read_existing_cas_object(path)?;
                                    if existing != bytes {
                                        return Err(
                                            CellSplitExecutionErrorV1::ArtifactDigestMismatch,
                                        );
                                    }
                                    existing_file.sync_all()?;
                                    self.root_file()?.sync_all()?;
                                    return Ok(());
                                }
                                Err(error) => return Err(error.into()),
                            }
                        }
                        Ok((_, _)) | Err(CellSplitExecutionErrorV1::ArtifactDigestMismatch) => {
                            let _ = fs::remove_file(temporary);
                        }
                        Err(CellSplitExecutionErrorV1::ArtifactTooLarge) => {
                            let _ = fs::remove_file(temporary);
                        }
                        Err(error) => return Err(error),
                    }
                }
                Err(error) => return Err(error.into()),
            }
        }
        Err(CellSplitExecutionErrorV1::Busy)
    }
}

/// Reopen an existing object without following a symlink on Unix.  `create_new`
/// protects the first writer, but the idempotent retry path must also protect
/// the read-back: a raced symlink must never redirect the CAS verification to
/// an arbitrary file outside the canonical root.
fn open_existing_cas_object(path: &Path) -> Result<File, CellSplitExecutionErrorV1> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;

        return OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW)
            .open(path)
            .map_err(CellSplitExecutionErrorV1::from);
    }

    #[cfg(not(unix))]
    {
        let metadata = fs::symlink_metadata(path)?;
        if metadata.file_type().is_symlink() {
            return Err(CellSplitExecutionErrorV1::Io(io::ErrorKind::InvalidData));
        }
        File::open(path).map_err(CellSplitExecutionErrorV1::from)
    }
}

fn read_existing_cas_object(path: &Path) -> Result<(File, Vec<u8>), CellSplitExecutionErrorV1> {
    let metadata = fs::symlink_metadata(path)?;
    if !metadata.file_type().is_file() {
        return Err(CellSplitExecutionErrorV1::Io(io::ErrorKind::InvalidData));
    }
    if metadata.len() > MAX_ARTIFACT_BYTES as u64 {
        return Err(CellSplitExecutionErrorV1::ArtifactTooLarge);
    }
    let mut file = open_existing_cas_object(path)?;
    let mut bytes = Vec::with_capacity(metadata.len() as usize);
    (&mut file)
        .take((MAX_ARTIFACT_BYTES as u64).saturating_add(1))
        .read_to_end(&mut bytes)?;
    if bytes.len() > MAX_ARTIFACT_BYTES {
        return Err(CellSplitExecutionErrorV1::ArtifactTooLarge);
    }
    Ok((file, bytes))
}

