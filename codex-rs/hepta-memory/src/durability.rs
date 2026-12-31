//! File and directory acknowledgements at the existing owner boundaries.

pub(crate) fn sync_all(file: &std::fs::File) -> std::io::Result<()> {
    #[cfg(feature = "hia-native")]
    {
        codex_utils_hia_native::fd_sync::sync_all(file)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        file.sync_all()
    }
}
