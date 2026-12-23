//! Qualification scope correlation only. The source, Memory installer, actual
//! Core lifecycle, final HTTP bytes and terminal all use their real paths.
//! A production Objective-to-Core submission owner is still required.

use std::sync::Arc;
use std::sync::Weak;

use codex_core::config::Config;
use codex_extension_api::ExtensionFuture;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_extension_api::TurnLifecycleContributor;
use codex_extension_api::TurnStartInput;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory_extension::HeptaMemoryThreadConfig;
use pretty_assertions::assert_eq;

use super::ActualMemoryInput;

struct QualificationScopeStager {
    owner: Weak<ObjectiveMemoryInputOwnerV1>,
    source: Arc<ActualMemoryInput>,
}

impl TurnLifecycleContributor for QualificationScopeStager {
    fn on_turn_start<'a>(&'a self, input: TurnStartInput<'a>) -> ExtensionFuture<'a, ()> {
        Box::pin(async move {
            assert!(
                self.source.source.get().is_some(),
                "original signed Objective must precede the actual turn"
            );
            assert_eq!(input.turn_id, input.turn_store.level_id());
            self.owner
                .upgrade()
                .expect("original host owner is alive")
                .stage(
                    input.thread_store.level_id(),
                    input.turn_id,
                    self.source.clone(),
                )
                .expect("stage real IDs before the Memory lifecycle callback and turn task");
        })
    }
}

pub(super) fn install(
    builder: &mut ExtensionRegistryBuilder<Config>,
    source: Arc<ActualMemoryInput>,
) -> Arc<ObjectiveMemoryInputOwnerV1> {
    let owner = Arc::new(ObjectiveMemoryInputOwnerV1::new(1).expect("one actual turn"));
    builder.turn_lifecycle_contributor(Arc::new(QualificationScopeStager {
        owner: Arc::downgrade(&owner),
        source,
    }));
    codex_hepta_memory_extension::install_with_objective_memory_input(
        builder,
        None,
        CognitiveRuntime::Absent,
        None,
        false,
        None,
        false,
        None,
        Some(owner.host()),
        |_| Some(HeptaMemoryThreadConfig::conservative_read_only_proposal()),
    );
    owner
}
