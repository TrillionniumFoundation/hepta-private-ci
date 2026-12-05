use codex_extension_api::ModelProviderPolicyError;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::FederationProductControl;

pub(super) struct FederatedReadBinding<'a> {
    pub(super) query_sha256: &'a Sha256Digest,
    pub(super) diagnostics_sha256: &'a Sha256Digest,
}

pub(super) struct CancelFederationOnDrop(Option<FederationProductControl>);

impl CancelFederationOnDrop {
    pub(super) fn new(control: FederationProductControl) -> Self {
        Self(Some(control))
    }

    pub(super) fn disarm(&mut self) {
        self.0 = None;
    }
}

impl Drop for CancelFederationOnDrop {
    fn drop(&mut self) {
        if let Some(control) = self.0.take() {
            control.cancel();
        }
    }
}

pub(super) fn require_uncancelled(
    control: &FederationProductControl,
) -> Result<(), ModelProviderPolicyError> {
    if control.is_cancelled() {
        return Err(ModelProviderPolicyError::new(
            "federated_memory_final_use_cancelled",
            "federated memory read was cancelled before provider dispatch",
        ));
    }
    Ok(())
}

#[cfg(test)]
#[path = "federation_control_tests.rs"]
mod tests;
