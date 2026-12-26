use std::collections::HashMap;
use std::sync::Arc;

use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use codex_utils_path_uri::PathUri;
use tokio::io;
use tokio::sync::Mutex;
use tokio::sync::OnceCell;
use tracing::trace;

use crate::CopyOptions;
use crate::CreateDirectoryOptions;
use crate::ExecServerError;
use crate::ExecutorFileSystem;
use crate::ExecutorFileSystemFuture;
use crate::FileMetadata;
use crate::FileSystemReadStream;
use crate::FileSystemResult;
use crate::FileSystemSandboxContext;
use crate::GetMetadataOptions;
use crate::ReadDirectoryEntry;
use crate::ReadFileOptions;
use crate::RemoveOptions;
use crate::WalkOptions;
use crate::WalkOutcome;
use crate::WriteFileOptions;
use crate::authorized_read_error::AuthorizedReadRpcError;
use crate::client::LazyRemoteExecServerClient;
use crate::fs_helper::FILE_SYSTEM_UNSUPPORTED_CODE;
use crate::protocol::FsCanonicalizeParams;
use crate::protocol::FsCopyParams;
use crate::protocol::FsCreateDirectoryParams;
use crate::protocol::FsGetMetadataParams;
use crate::protocol::FsReadDirectoryParams;
use crate::protocol::FsReadFileAuthorizedParams;
use crate::protocol::FsReadFileParams;
use crate::protocol::FsRemoveParams;
use crate::protocol::FsWalkParams;
use crate::protocol::FsWriteFileParams;
use crate::rpc::AUTHORIZED_READ_BOUND_EXCEEDED_ERROR_CODE;

const INVALID_REQUEST_ERROR_CODE: i64 = -32600;
const METHOD_NOT_FOUND_ERROR_CODE: i64 = -32601;
const NOT_FOUND_ERROR_CODE: i64 = -32004;
const INVALID_READ_BOUND: &str =
    "authorized file read bound must leave room for an overflow sentinel";
const READ_EXCEEDED: &str = "remote authorized file read exceeded its bound";

#[path = "remote_file_stream.rs"]
mod file_stream;

type InFlightMetadataRequest = OnceCell<Result<FileMetadata, Arc<io::Error>>>;

pub(crate) struct RemoteFileSystem {
    client: LazyRemoteExecServerClient,
    metadata_requests: Mutex<HashMap<PathUri, Arc<InFlightMetadataRequest>>>,
}

impl RemoteFileSystem {
    pub(crate) fn new(client: LazyRemoteExecServerClient) -> Self {
        trace!("remote fs new");
        Self {
            client,
            metadata_requests: Mutex::new(HashMap::new()),
        }
    }

    async fn canonicalize(
        &self,
        path: &PathUri,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<PathUri> {
        trace!("remote fs canonicalize");
        let client = self.client.get().await.map_err(map_remote_error)?;
        let response = client
            .fs_canonicalize(FsCanonicalizeParams {
                path: path.clone(),
                sandbox: remote_sandbox_context(sandbox),
            })
            .await
            .map_err(map_remote_error)?;
        Ok(response.path)
    }

    async fn read_file(
        &self,
        path: &PathUri,
        options: ReadFileOptions,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<Vec<u8>> {
        trace!("remote fs read_file");
        let client = self.client.get().await.map_err(map_remote_error)?;
        let response = client
            .fs_read_file(FsReadFileParams {
                path: path.clone(),
                follow_symlinks: (!options.follow_symlinks).then_some(false),
                sandbox: remote_sandbox_context(sandbox),
            })
            .await
            .map_err(map_remote_error)?;
        STANDARD.decode(response.data_base64).map_err(|err| {
            io::Error::new(
                io::ErrorKind::InvalidData,
                format!("remote fs/readFile returned invalid base64 dataBase64: {err}"),
            )
        })
    }

    async fn read_file_bounded_authorized(
        &self,
        path: &PathUri,
        sandbox: &FileSystemSandboxContext,
        max_bytes: usize,
    ) -> FileSystemResult<Vec<u8>> {
        let max_bytes_u64 = u64::try_from(max_bytes)
            .ok()
            .filter(|_| max_bytes > 0 && max_bytes.checked_add(1).is_some())
            .ok_or_else(invalid_authorized_read_bound)?;
        let client = self
            .client
            .get()
            .await
            .map_err(map_authorized_read_remote_error)?;
        let info = client
            .environment_info()
            .await
            .map_err(map_authorized_read_remote_error)?;
        if !info.capabilities.stable_handle_authorized_read {
            return Err(unsupported_authorized_read());
        }
        let response = client
            .fs_read_file_authorized_classified(FsReadFileAuthorizedParams {
                path: path.clone(),
                sandbox: sandbox.clone().drop_cwd_if_unused(),
                max_bytes: max_bytes_u64,
            })
            .await
            .map_err(map_classified_authorized_read_remote_error)?;
        let max_encoded_len = max_bytes
            .checked_add(2)
            .and_then(|len| (len / 3).checked_mul(4))
            .unwrap_or(usize::MAX);
        if response.data_base64.len() > max_encoded_len {
            return Err(invalid_authorized_read_data(READ_EXCEEDED));
        }
        let bytes = STANDARD
            .decode(response.data_base64)
            .map_err(|_| invalid_authorized_read_data("invalid remote authorized read data"))?;
        if bytes.len() > max_bytes {
            return Err(invalid_authorized_read_data(READ_EXCEEDED));
        }
        Ok(bytes)
    }

    async fn read_file_stream(
        &self,
        path: &PathUri,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<FileSystemReadStream> {
        trace!("remote fs read_file_stream");
        let client = self.client.get().await.map_err(map_remote_error)?;
        file_stream::open(client, path.clone(), remote_sandbox_context(sandbox)).await
    }

    async fn write_file(
        &self,
        path: &PathUri,
        contents: Vec<u8>,
        options: WriteFileOptions,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<()> {
        trace!("remote fs write_file");
        let client = self.client.get().await.map_err(map_remote_error)?;
        let result = client
            .fs_write_file(FsWriteFileParams {
                path: path.clone(),
                data_base64: STANDARD.encode(contents),
                follow_symlinks: (!options.follow_symlinks).then_some(false),
                sandbox: remote_sandbox_context(sandbox),
            })
            .await;
        self.metadata_requests.lock().await.clear();
        result.map_err(map_remote_error)?;
        Ok(())
    }

    async fn create_directory(
        &self,
        path: &PathUri,
        options: CreateDirectoryOptions,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<()> {
        trace!("remote fs create_directory");
        let client = self.client.get().await.map_err(map_remote_error)?;
        let result = client
            .fs_create_directory(FsCreateDirectoryParams {
                path: path.clone(),
                recursive: Some(options.recursive),
                follow_symlinks: (!options.follow_symlinks).then_some(false),
                sandbox: remote_sandbox_context(sandbox),
            })
            .await;
        self.metadata_requests.lock().await.clear();
        result.map_err(map_remote_error)?;
        Ok(())
    }

    /// Shares identical unsandboxed metadata requests only while their RPC remains in flight.
    async fn get_metadata(
        &self,
        path: &PathUri,
        options: GetMetadataOptions,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<FileMetadata> {
        if sandbox.is_some() || !options.follow_symlinks {
            return self.get_metadata_uncached(path, options, sandbox).await;
        }

        let request = {
            let mut requests = self.metadata_requests.lock().await;
            requests.retain(|_, in_flight| Arc::strong_count(in_flight) > 1);
            Arc::clone(requests.entry(path.clone()).or_default())
        };
        let result = match request
            .get_or_init(|| async {
                self.get_metadata_uncached(path, options, /*sandbox*/ None)
                    .await
                    .map_err(Arc::new)
            })
            .await
        {
            Ok(metadata) => Ok(metadata.clone()),
            Err(error) => Err(io::Error::new(error.kind(), error.to_string())),
        };

        let mut requests = self.metadata_requests.lock().await;
        if requests
            .get(path)
            .is_some_and(|in_flight| Arc::ptr_eq(in_flight, &request))
        {
            requests.remove(path);
        }

        result
    }

    /// Sends a fresh metadata request without sharing another caller's sandbox or result.
    async fn get_metadata_uncached(
        &self,
        path: &PathUri,
        options: GetMetadataOptions,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<FileMetadata> {
        trace!("remote fs get_metadata");
        let client = self.client.get().await.map_err(map_remote_error)?;
        let response = client
            .fs_get_metadata(FsGetMetadataParams {
                path: path.clone(),
                follow_symlinks: (!options.follow_symlinks).then_some(false),
                sandbox: remote_sandbox_context(sandbox),
            })
            .await
            .map_err(map_remote_error)?;
        Ok(FileMetadata {
            is_directory: response.is_directory,
            is_file: response.is_file,
            is_symlink: response.is_symlink,
            size: response.size,
            created_at_ms: response.created_at_ms,
            modified_at_ms: response.modified_at_ms,
        })
    }

    async fn read_directory(
        &self,
        path: &PathUri,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<Vec<ReadDirectoryEntry>> {
        trace!("remote fs read_directory");
        let client = self.client.get().await.map_err(map_remote_error)?;
        let response = client
            .fs_read_directory(FsReadDirectoryParams {
                path: path.clone(),
                sandbox: remote_sandbox_context(sandbox),
            })
            .await
            .map_err(map_remote_error)?;
        Ok(response
            .entries
            .into_iter()
            .map(|entry| ReadDirectoryEntry {
                file_name: entry.file_name,
                is_directory: entry.is_directory,
                is_file: entry.is_file,
            })
            .collect())
    }

    async fn walk(
        &self,
        path: &PathUri,
        options: WalkOptions,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<WalkOutcome> {
        trace!("remote fs walk");
        let client = self.client.get().await.map_err(map_remote_error)?;
        client
            .fs_walk(FsWalkParams {
                path: path.clone(),
                options,
                sandbox: remote_sandbox_context(sandbox),
            })
            .await
            .map_err(map_remote_error)
    }

    async fn remove(
        &self,
        path: &PathUri,
        options: RemoveOptions,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<()> {
        trace!("remote fs remove");
        let client = self.client.get().await.map_err(map_remote_error)?;
        let result = client
            .fs_remove(FsRemoveParams {
                path: path.clone(),
                recursive: Some(options.recursive),
                force: Some(options.force),
                follow_symlinks: (!options.follow_symlinks).then_some(false),
                sandbox: remote_sandbox_context(sandbox),
            })
            .await;
        self.metadata_requests.lock().await.clear();
        result.map_err(map_remote_error)?;
        Ok(())
    }

    async fn copy(
        &self,
        source_path: &PathUri,
        destination_path: &PathUri,
        options: CopyOptions,
        sandbox: Option<&FileSystemSandboxContext>,
    ) -> FileSystemResult<()> {
        trace!("remote fs copy");
        let client = self.client.get().await.map_err(map_remote_error)?;
        let result = client
            .fs_copy(FsCopyParams {
                source_path: source_path.clone(),
                destination_path: destination_path.clone(),
                recursive: options.recursive,
                sandbox: remote_sandbox_context(sandbox),
            })
            .await;
        self.metadata_requests.lock().await.clear();
        result.map_err(map_remote_error)?;
        Ok(())
    }
}

impl ExecutorFileSystem for RemoteFileSystem {
    fn canonicalize<'a>(
        &'a self,
        path: &'a PathUri,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, PathUri> {
        Box::pin(RemoteFileSystem::canonicalize(self, path, sandbox))
    }

    fn read_file<'a>(
        &'a self,
        path: &'a PathUri,
        options: ReadFileOptions,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, Vec<u8>> {
        Box::pin(RemoteFileSystem::read_file(self, path, options, sandbox))
    }

    fn read_file_bounded_authorized<'a>(
        &'a self,
        path: &'a PathUri,
        sandbox: &'a FileSystemSandboxContext,
        max_bytes: usize,
    ) -> ExecutorFileSystemFuture<'a, Vec<u8>> {
        Box::pin(RemoteFileSystem::read_file_bounded_authorized(
            self, path, sandbox, max_bytes,
        ))
    }

    fn read_file_stream<'a>(
        &'a self,
        path: &'a PathUri,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, FileSystemReadStream> {
        Box::pin(RemoteFileSystem::read_file_stream(self, path, sandbox))
    }

    fn write_file<'a>(
        &'a self,
        path: &'a PathUri,
        contents: Vec<u8>,
        options: WriteFileOptions,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, ()> {
        Box::pin(RemoteFileSystem::write_file(
            self, path, contents, options, sandbox,
        ))
    }

    fn create_directory<'a>(
        &'a self,
        path: &'a PathUri,
        options: CreateDirectoryOptions,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, ()> {
        Box::pin(RemoteFileSystem::create_directory(
            self, path, options, sandbox,
        ))
    }

    fn get_metadata<'a>(
        &'a self,
        path: &'a PathUri,
        options: GetMetadataOptions,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, FileMetadata> {
        Box::pin(RemoteFileSystem::get_metadata(self, path, options, sandbox))
    }

    fn read_directory<'a>(
        &'a self,
        path: &'a PathUri,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, Vec<ReadDirectoryEntry>> {
        Box::pin(RemoteFileSystem::read_directory(self, path, sandbox))
    }

    fn walk<'a>(
        &'a self,
        path: &'a PathUri,
        options: WalkOptions,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, WalkOutcome> {
        Box::pin(RemoteFileSystem::walk(self, path, options, sandbox))
    }

    fn remove<'a>(
        &'a self,
        path: &'a PathUri,
        options: RemoveOptions,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, ()> {
        Box::pin(RemoteFileSystem::remove(self, path, options, sandbox))
    }

    fn copy<'a>(
        &'a self,
        source_path: &'a PathUri,
        destination_path: &'a PathUri,
        options: CopyOptions,
        sandbox: Option<&'a FileSystemSandboxContext>,
    ) -> ExecutorFileSystemFuture<'a, ()> {
        Box::pin(RemoteFileSystem::copy(
            self,
            source_path,
            destination_path,
            options,
            sandbox,
        ))
    }
}

fn remote_sandbox_context(
    sandbox: Option<&FileSystemSandboxContext>,
) -> Option<FileSystemSandboxContext> {
    sandbox
        .cloned()
        .map(FileSystemSandboxContext::drop_cwd_if_unused)
}

fn map_remote_error(error: ExecServerError) -> io::Error {
    match error {
        ExecServerError::Server { code, message } if code == NOT_FOUND_ERROR_CODE => {
            io::Error::new(io::ErrorKind::NotFound, message)
        }
        ExecServerError::Server { code, message } if code == INVALID_REQUEST_ERROR_CODE => {
            io::Error::new(io::ErrorKind::InvalidInput, message)
        }
        ExecServerError::Server { code, message } if code == FILE_SYSTEM_UNSUPPORTED_CODE => {
            io::Error::new(io::ErrorKind::Unsupported, message)
        }
        ExecServerError::Server { message, .. } => io::Error::other(message),
        ExecServerError::Closed | ExecServerError::Disconnected(_) => {
            io::Error::new(io::ErrorKind::BrokenPipe, "exec-server transport closed")
        }
        _ => io::Error::other(error.to_string()),
    }
}

fn invalid_authorized_read_bound() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, INVALID_READ_BOUND)
}

fn invalid_authorized_read_data(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn unsupported_authorized_read() -> io::Error {
    io::Error::new(
        io::ErrorKind::Unsupported,
        "remote exec-server does not support stable-handle authorized reads",
    )
}

fn map_classified_authorized_read_remote_error(error: AuthorizedReadRpcError) -> io::Error {
    match error.failure {
        Some(failure) => failure.into_io_error(),
        None => map_authorized_read_remote_error(error.error),
    }
}

fn map_authorized_read_remote_error(error: ExecServerError) -> io::Error {
    match error {
        ExecServerError::Server {
            code: AUTHORIZED_READ_BOUND_EXCEEDED_ERROR_CODE,
            ..
        } => io::Error::new(
            io::ErrorKind::InvalidData,
            "authorized file read exceeds bound",
        ),
        ExecServerError::Server {
            code: -32603,
            message,
        } if message == "authorized file read exceeds bound" => {
            // Preserve the legacy server's bounded-read failure without forwarding
            // arbitrary server messages or returning a truncated prefix.
            invalid_authorized_read_data(READ_EXCEEDED)
        }
        ExecServerError::Server { code, .. } if code == METHOD_NOT_FOUND_ERROR_CODE => {
            unsupported_authorized_read()
        }
        ExecServerError::Server {
            code: INVALID_REQUEST_ERROR_CODE | -32602,
            ..
        } => io::Error::new(
            io::ErrorKind::InvalidInput,
            "remote authorized file read is not permitted",
        ),
        ExecServerError::Server { code, .. } if code == NOT_FOUND_ERROR_CODE => io::Error::new(
            io::ErrorKind::NotFound,
            "remote authorized file is unavailable",
        ),
        ExecServerError::Closed | ExecServerError::Disconnected(_) => {
            io::Error::new(io::ErrorKind::BrokenPipe, "exec-server transport closed")
        }
        _ => io::Error::other("remote authorized file read failed"),
    }
}

#[cfg(all(test, any(unix, windows)))]
#[path = "remote_file_system_path_uri_tests.rs"]
mod path_uri_tests;

#[cfg(test)]
#[path = "remote_file_system_authorized_error_tests.rs"]
mod authorized_error_tests;

#[cfg(test)]
mod tests {
    use codex_protocol::models::PermissionProfile;
    use codex_protocol::permissions::FileSystemAccessMode;
    use codex_protocol::permissions::FileSystemPath;
    use codex_protocol::permissions::FileSystemSandboxEntry;
    use codex_protocol::permissions::FileSystemSandboxPolicy;
    use codex_protocol::permissions::FileSystemSpecialPath;
    use codex_protocol::permissions::NetworkSandboxPolicy;
    use codex_utils_absolute_path::AbsolutePathBuf;
    use codex_utils_path_uri::PathUri;
    use pretty_assertions::assert_eq;

    use super::*;

    #[test]
    fn remote_filesystem_preserves_typed_unavailable_execution() {
        let unsupported = crate::fs_helper::map_fs_error(io::Error::new(
            io::ErrorKind::Unsupported,
            "filesystem execution is unavailable",
        ));
        let error = map_remote_error(ExecServerError::Server {
            code: unsupported.code,
            message: unsupported.message,
        });
        assert_eq!(error.kind(), io::ErrorKind::Unsupported);
        assert_eq!(error.to_string(), "filesystem execution is unavailable");
    }

    #[test]
    fn remote_sandbox_context_drops_unused_cwd() {
        let policy = FileSystemSandboxPolicy::restricted(vec![FileSystemSandboxEntry {
            path: FileSystemPath::Path {
                path: absolute_test_path("remote-root").into(),
            },
            access: FileSystemAccessMode::Read,
            missing_path_behavior: None,
        }]);
        let permissions =
            PermissionProfile::from_runtime_permissions(&policy, NetworkSandboxPolicy::Restricted);
        let sandbox_context = FileSystemSandboxContext::from_permission_profile_with_cwd(
            permissions,
            path_uri("host-checkout"),
        );

        let remote_context =
            remote_sandbox_context(Some(&sandbox_context)).expect("remote sandbox context");

        assert_eq!(remote_context.cwd, None);
    }

    #[test]
    fn remote_sandbox_context_preserves_required_cwd() {
        let policy = FileSystemSandboxPolicy::restricted(vec![FileSystemSandboxEntry {
            path: FileSystemPath::Special {
                value: FileSystemSpecialPath::project_roots(/*subpath*/ None),
            },
            access: FileSystemAccessMode::Write,
            missing_path_behavior: None,
        }]);
        let permissions =
            PermissionProfile::from_runtime_permissions(&policy, NetworkSandboxPolicy::Restricted);
        let cwd = path_uri("host-checkout");
        let sandbox_context =
            FileSystemSandboxContext::from_permission_profile_with_cwd(permissions, cwd.clone());

        let remote_context =
            remote_sandbox_context(Some(&sandbox_context)).expect("remote sandbox context");

        assert_eq!(remote_context.cwd, Some(cwd));
    }

    #[test]
    fn transport_errors_map_to_broken_pipe() {
        let errors = [
            ExecServerError::Closed,
            ExecServerError::Disconnected("exec-server transport disconnected".to_string()),
        ];

        let mapped_errors = errors
            .into_iter()
            .map(|error| {
                let error = map_remote_error(error);
                (error.kind(), error.to_string())
            })
            .collect::<Vec<_>>();

        assert_eq!(
            mapped_errors,
            vec![
                (
                    io::ErrorKind::BrokenPipe,
                    "exec-server transport closed".to_string()
                ),
                (
                    io::ErrorKind::BrokenPipe,
                    "exec-server transport closed".to_string()
                ),
            ]
        );
    }

    #[test]
    fn typed_authorized_read_errors_preserve_fixed_kind_and_message() {
        use crate::authorized_read_error::AuthorizedReadFailure;

        for (failure, expected_kind, expected_message) in [
            (
                AuthorizedReadFailure::PermissionDenied,
                io::ErrorKind::PermissionDenied,
                "Permission denied",
            ),
            (
                AuthorizedReadFailure::BoundExceeded,
                io::ErrorKind::InvalidData,
                "authorized file read exceeds bound",
            ),
        ] {
            let error = map_classified_authorized_read_remote_error(AuthorizedReadRpcError {
                failure: Some(failure),
                error: ExecServerError::Server {
                    code: failure.rpc_error().code,
                    message: "secret peer detail".to_string(),
                },
            });
            assert_eq!(error.kind(), expected_kind);
            assert_eq!(error.to_string(), expected_message);
        }
    }

    #[test]
    fn old_peer_or_unknown_metadata_uses_existing_redacted_error_fallback() {
        for (code, expected_kind, expected_message) in [
            (
                -32600,
                io::ErrorKind::InvalidInput,
                "remote authorized file read is not permitted",
            ),
            (
                -32602,
                io::ErrorKind::InvalidInput,
                "remote authorized file read is not permitted",
            ),
            (
                -32603,
                io::ErrorKind::Other,
                "remote authorized file read failed",
            ),
            (
                -32601,
                io::ErrorKind::Unsupported,
                "remote exec-server does not support stable-handle authorized reads",
            ),
            (
                -32004,
                io::ErrorKind::NotFound,
                "remote authorized file is unavailable",
            ),
            (
                -32099,
                io::ErrorKind::Other,
                "remote authorized file read failed",
            ),
        ] {
            let error = map_classified_authorized_read_remote_error(
                AuthorizedReadRpcError::unclassified(ExecServerError::Server {
                    code,
                    message: "secret peer detail".to_string(),
                }),
            );
            assert_eq!(error.kind(), expected_kind);
            assert_eq!(error.to_string(), expected_message);
        }
    }

    #[test]
    fn authorized_read_transport_errors_are_fixed() {
        for error in [
            ExecServerError::Closed,
            ExecServerError::Disconnected("secret transport detail".to_string()),
        ] {
            let error = map_authorized_read_remote_error(error);
            assert_eq!(error.kind(), io::ErrorKind::BrokenPipe);
            assert_eq!(error.to_string(), "exec-server transport closed");
        }
    }

    #[test]
    fn authorized_read_oversize_error_preserves_kind_without_server_details() {
        let error = map_authorized_read_remote_error(ExecServerError::Server {
            code: -32603,
            message: "authorized file read exceeds bound".to_string(),
        });
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
        assert_eq!(error.to_string(), READ_EXCEEDED);

        for (code, message) in [
            (
                -32603,
                "authorized file read exceeds bound: /private/secret",
            ),
            (-1, "authorized file read exceeds bound"),
            (-32603, "/private/secret internal failure"),
        ] {
            let error = map_authorized_read_remote_error(ExecServerError::Server {
                code,
                message: message.to_string(),
            });
            assert_eq!(error.kind(), io::ErrorKind::Other);
            assert_eq!(error.to_string(), "remote authorized file read failed");
        }
    }

    fn absolute_test_path(name: &str) -> AbsolutePathBuf {
        let path = std::env::temp_dir().join(name);
        AbsolutePathBuf::from_absolute_path(&path).expect("absolute path")
    }

    fn path_uri(name: &str) -> PathUri {
        PathUri::from_abs_path(&absolute_test_path(name))
    }
}
