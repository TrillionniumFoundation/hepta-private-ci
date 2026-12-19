use codex_protocol::models::ContentItemKind;

use super::ContextualUserFragment;

/// Exact context.compiler policy text for one physical provider send.
///
/// Core owns the host budget and digest validation. Rendering preserves the
/// prepared bytes without wrappers or history changes. Raw text is not exposed
/// through debug formatting or serialization on this fragment.
pub(crate) struct ContextCompilerDeveloperPolicy {
    content: String,
}

impl ContextCompilerDeveloperPolicy {
    pub(crate) fn new(content: String) -> Self {
        Self { content }
    }
}

impl ContextualUserFragment for ContextCompilerDeveloperPolicy {
    fn role(&self) -> &'static str {
        "developer"
    }

    fn content_kind(&self) -> ContentItemKind {
        ContentItemKind("hepta.context_compiler_policy".to_owned())
    }

    fn markers(&self) -> (&'static str, &'static str) {
        Self::type_markers()
    }

    fn type_markers() -> (&'static str, &'static str) {
        ("", "")
    }

    fn body(&self) -> String {
        self.content.clone()
    }
}
