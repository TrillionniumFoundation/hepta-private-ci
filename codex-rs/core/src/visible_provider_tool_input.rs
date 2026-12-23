//! A private handoff of an already observed submitted-input projection.
//! The public record has no constructor or Deserialize and grants no use.

use std::sync::Weak;

use super::*;

#[derive(Clone)]
pub(crate) struct VisibleProviderSourceIdentity {
    state: Weak<Mutex<CaptureState>>,
}

/// Historical input projection from this host's real UserInput and encoded
/// request observer. It is neither the complete prompt nor a source-use grant.
#[derive(Serialize)]
pub struct ProviderToolInputV1 {
    schema: &'static str,
    binding: VisibleProviderBindingV1,
    encoded_body_sha256: String,
    #[serde(serialize_with = "serialize_source")]
    input_source: Arc<SubmittedUserInput>,
    input_item_index: usize,
}

impl ProviderToolInputV1 {
    pub fn binding(&self) -> &VisibleProviderBindingV1 {
        &self.binding
    }
    pub fn encoded_body_sha256(&self) -> &str {
        &self.encoded_body_sha256
    }
    pub fn user_text(&self) -> &[String] {
        &self.input_source.text
    }
    pub fn input_request_item_id(&self) -> &str {
        &self.input_source.request_item_id
    }
    pub fn input_item_index(&self) -> usize {
        self.input_item_index
    }
}

impl VisibleProviderCaptureV1 {
    pub(crate) fn tool_source_identity(&self) -> VisibleProviderSourceIdentity {
        VisibleProviderSourceIdentity {
            state: Arc::downgrade(&self.state),
        }
    }
}

impl PendingVisibleAttempt {
    // The caller must first reserve its own bounded material slot. The source
    // owner check is the admission cut; stop cannot erase an admitted snapshot.
    // Never hold owner and pending locks together (complete takes them in the
    // other order). A completed pending value has already removed its source.
    pub(crate) fn input_for_tool(
        &self,
        expected: &VisibleProviderSourceIdentity,
    ) -> Option<ProviderToolInputV1> {
        let owner = expected.state.upgrade()?;
        if !Arc::ptr_eq(&owner, &self.owner.state) || !owner.lock().ok()?.enabled {
            return None;
        }
        let state = self.state.lock().ok()?;
        if state.invalid || state.completed {
            return None;
        }
        Some(ProviderToolInputV1 {
            schema: "hepta-host-submitted-provider-input-v1",
            binding: self.binding.clone(),
            encoded_body_sha256: state.encoded_body_sha256.clone()?,
            input_source: Arc::clone(state.source.as_ref()?),
            input_item_index: self.input_item_index,
        })
    }
}
