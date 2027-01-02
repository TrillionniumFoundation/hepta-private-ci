//! Concrete entry semantics for protected dispatch. The opaque public value
//! cannot turn an arbitrary future into a synchronous external effect.

use super::*;
use crate::CognitiveSourceOutboxTarget;
use crate::ProductionAndroidTextTarget;
use crate::ProductionCalculatorTarget;
use crate::ProductionHos2Target;
use crate::ProductionNotesTarget;

/// A target-owned entry adapter. Only this crate constructs the variants.
/// A wrapper may delegate this value, but dispatch then calls that concrete
/// adapter, never the wrapper's unconstrained asynchronous `dispatch`.
#[derive(Clone, Copy)]
pub struct ProductionTargetEntry<'a>(EntryKind<'a>);

#[derive(Clone, Copy)]
enum EntryKind<'a> {
    Unsupported,
    Notes(&'a ProductionNotesTarget),
    Calculator(&'a ProductionCalculatorTarget),
    Hos2(&'a ProductionHos2Target),
    AndroidText(&'a ProductionAndroidTextTarget),
    Cognitive(&'a CognitiveSourceOutboxTarget),
}

impl<'a> ProductionTargetEntry<'a> {
    pub(crate) fn unsupported() -> Self {
        Self(EntryKind::Unsupported)
    }

    pub(crate) fn notes(target: &'a ProductionNotesTarget) -> Self {
        Self(EntryKind::Notes(target))
    }

    pub(crate) fn calculator(target: &'a ProductionCalculatorTarget) -> Self {
        Self(EntryKind::Calculator(target))
    }

    pub(crate) fn hos2(target: &'a ProductionHos2Target) -> Self {
        Self(EntryKind::Hos2(target))
    }

    pub(crate) fn android_text(target: &'a ProductionAndroidTextTarget) -> Self {
        Self(EntryKind::AndroidText(target))
    }

    pub(crate) fn cognitive(target: &'a CognitiveSourceOutboxTarget) -> Self {
        Self(EntryKind::Cognitive(target))
    }

    /// Call before claiming an operation or consuming a FinalUse nonce.
    pub(super) fn require_compatible(
        &self,
        store: &CognitiveStore,
        destination: &str,
        topic: &str,
    ) -> Result<(), ProductionWriterError> {
        let valid = match self.0 {
            EntryKind::Unsupported => false,
            EntryKind::Notes(target) => {
                destination == target.destination_id()
                    && crate::production_notes::is_notes_topic(topic)
            }
            EntryKind::Calculator(target) => {
                destination == target.destination_id()
                    && topic == crate::CALCULATOR_EVALUATE_TOPIC_V1
            }
            EntryKind::Hos2(target) => {
                destination == target.destination_id() && topic == crate::HOS2_INSTALL_TOPIC_V1
            }
            EntryKind::AndroidText(target) => {
                destination == target.destination_id() && topic == crate::ANDROID_SET_TEXT_TOPIC_V1
            }
            EntryKind::Cognitive(target) => {
                destination == target.destination_id()
                    && topic == crate::COGNITIVE_SOURCE_TOPIC_V1
                    && target.shares_store_generation(store)
            }
        };
        if !valid {
            return Err(ProductionWriterError::Invalid(
                "managed dispatch requires a concrete compatible target entry".to_string(),
            ));
        }
        Ok(())
    }

    pub(super) fn internal_cognitive(&self) -> Option<&'a CognitiveSourceOutboxTarget> {
        match self.0 {
            EntryKind::Cognitive(target) => Some(target),
            _ => None,
        }
    }

    /// Use the concrete adapter's synchronous admission contract before returning
    /// its future. A typed consumer refusal proves non-entry; the caller retains
    /// the qualified asynchronous FinalUse guard through the returned future.
    /// No user-supplied wrapper method is called through this path.
    pub(super) fn dispatch_sync(
        &self,
        request: ProductionDispatchRequest,
    ) -> Result<ProductionDispatchFuture<'a>, ProductionWriterError> {
        match self.0 {
            EntryKind::Notes(target) => target
                .enter(request)
                .map_err(ProductionWriterError::ConsumerEntryRejected),
            EntryKind::Calculator(target) => target
                .enter(request)
                .map_err(ProductionWriterError::ConsumerEntryRejected),
            EntryKind::Hos2(target) => target
                .enter(request)
                .map_err(ProductionWriterError::ConsumerEntryRejected),
            EntryKind::AndroidText(target) => target
                .enter(request)
                .map_err(ProductionWriterError::ConsumerEntryRejected),
            EntryKind::Cognitive(_) | EntryKind::Unsupported => {
                Err(ProductionWriterError::Invalid(
                    "target has no protected synchronous external entry".to_string(),
                ))
            }
        }
    }
}

#[cfg(test)]
#[path = "production_target_entry_android_tests.rs"]
mod android_tests;
