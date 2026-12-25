use keyring_core::Error as KeyringError;
use std::sync::LazyLock;

// Preserve an explicitly installed store before one-time fallback initialization.
// The maintained facade owns platform selection and platform dependencies.
static DEFAULT_STORE_RESULT: LazyLock<Result<(), &'static KeyringError>> = LazyLock::new(|| {
    if keyring_core::get_default_store().is_some() {
        return Ok(());
    }
    keyring::Entry::store_status().as_ref().map(|_| ())
});

pub(crate) fn ensure_default_store() -> Result<(), KeyringError> {
    if keyring_core::get_default_store().is_some() {
        return Ok(());
    }
    DEFAULT_STORE_RESULT
        .as_ref()
        .map(|_| ())
        .map_err(|error| KeyringError::Invalid("default_store".to_string(), error.to_string()))
}
