//! Creation-only local accounts and the original protected credential writer.
use super::ensure_sandbox_user;
use super::ensure_sandbox_users_group;
use super::random_password;
use super::write_secrets;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_windows_sandbox::ProtectedCredentialState;
use codex_windows_sandbox::prepare_protected_sandbox_credentials;
use codex_windows_sandbox::require_private_accounts_absent;
use std::io::Write;
use std::path::Path;
use std::ptr;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ProvisioningOutcome {
    Created,
    Reused,
}

struct GeneratedPassword(String);
impl Drop for GeneratedPassword {
    fn drop(&mut self) {
        for byte in unsafe { self.0.as_bytes_mut() } {
            unsafe {
                ptr::write_volatile(byte, /*src*/ 0)
            };
        }
    }
}

pub(super) struct PasswordWide(pub(super) Vec<u16>);
impl Drop for PasswordWide {
    fn drop(&mut self) {
        for value in &mut self.0 {
            unsafe {
                ptr::write_volatile(value, /*src*/ 0)
            };
        }
    }
}

pub(super) fn provision_sandbox_users(
    codex_home: &Path,
    real_user: &str,
    offline_username: &str,
    online_username: &str,
    log: &mut dyn Write,
) -> Result<ProvisioningOutcome> {
    ensure!(
        offline_username == codex_windows_sandbox::OFFLINE_USERNAME
            && online_username == codex_windows_sandbox::ONLINE_USERNAME,
        "provisioning must name the two fixed local sandbox accounts"
    );
    let store = match prepare_protected_sandbox_credentials(codex_home, real_user)? {
        ProtectedCredentialState::Existing(mut file) => {
            file.verify_existing_accounts()
                .context("existing protected sandbox credentials failed native identity verification; no reset attempted")?;
            super::super::log_line(
                log,
                "reusing verified local sandbox identities; password and ciphertext are unchanged",
            )?;
            return Ok(ProvisioningOutcome::Reused);
        }
        ProtectedCredentialState::Vacant(store) => store,
    };
    // An account without this home's verified credentials is not ours to adopt.
    // A race after this read remains a nonzero NetUserAdd failure, never a reset.
    require_private_accounts_absent()?;
    let mut file = store.create_users_file()?;
    let offline_password = GeneratedPassword(random_password());
    let online_password = GeneratedPassword(random_password());
    let mut phase = "sandbox-group";
    let result = (|| {
        ensure_sandbox_users_group(log)?;
        phase = "offline-account-create";
        ensure_sandbox_user(offline_username, &offline_password.0, log)?;
        phase = "online-account-create";
        ensure_sandbox_user(online_username, &online_password.0, log)?;
        phase = "same-handle-protected-store-write";
        write_secrets(
            &mut file,
            offline_username,
            &offline_password.0,
            online_username,
            &online_password.0,
        )?;
        phase = "native-credential-readback";
        file.verify_existing_accounts()?;
        Ok::<(), anyhow::Error>(())
    })();
    if let Err(error) = result {
        // Keep partial accounts and the CREATE_NEW file as failure evidence.
        // Neither cleanup nor a later retry rotates a password or deletes the file.
        return Err(error).with_context(|| format!(
            "sandbox provisioning stopped in {phase}; partial account/store state is retained and readiness is not committed"
        ));
    }
    Ok(ProvisioningOutcome::Created)
}
