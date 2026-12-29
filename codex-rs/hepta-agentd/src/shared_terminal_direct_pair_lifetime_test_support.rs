//! Test-only retention of the actual model namespace, with no model construction.
//! Returned opaque model handles retain this same namespace in production.
//! This probe makes the independent owner-only lifetime observable to O08.
use super::SharedTerminalRuntimeOwnerV1;
use std::sync::Arc;
use std::sync::Weak;

pub(crate) struct RuntimeIdentityRetention {
    pub model_namespace: Arc<()>,
    pub owner_lifetime: Weak<()>,
}

pub(crate) fn retain_actual_namespace(
    owner: &SharedTerminalRuntimeOwnerV1,
) -> RuntimeIdentityRetention {
    RuntimeIdentityRetention {
        model_namespace: Arc::clone(&owner.identity),
        owner_lifetime: Arc::downgrade(&owner.direct_pair_lifetime),
    }
}
