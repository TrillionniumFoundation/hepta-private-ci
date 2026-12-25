use super::*;

use std::cell::Cell;

struct CountedSerializer<'a> {
    inner: &'a CanonicalPromptSerializerV3,
    calls: &'a Cell<usize>,
    wrong_role: bool,
}

impl ContextSerializerV2 for CountedSerializer<'_> {
    fn serializer_digest(&self) -> Digest32 {
        self.inner.serializer_digest()
    }

    fn template_digest(&self) -> Digest32 {
        self.inner.template_digest()
    }

    fn tool_schema_digest(&self) -> Digest32 {
        self.inner.tool_schema_digest()
    }

    fn serialize(
        &self,
        items: &[ContextRealizedItemV2],
    ) -> Result<ContextSerializationOutputV2, ContextCompilerV2Error> {
        self.calls.set(self.calls.get() + 1);
        let output = self.inner.serialize(items)?;
        let mut segments = output.segments().to_vec();
        if self.wrong_role {
            let item = segments
                .iter_mut()
                .find(|segment| segment.kind == ContextSerializationSegmentKindV2::Item)
                .expect("original item segment");
            item.role = Some(ContextRoleV2::Schema);
        }
        ContextSerializationOutputV2::new(output.payload().to_vec(), segments)
    }
}

struct CountedTokenizer<'a> {
    inner: &'a StrictTestAdapters,
    calls: &'a Cell<usize>,
}

impl ExactTokenizerV2 for CountedTokenizer<'_> {
    fn tokenizer_digest(&self) -> Digest32 {
        self.inner.tokenizer_digest()
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        self.calls.set(self.calls.get() + 1);
        self.inner.count_tokens(bytes)
    }
}

fn serializer_for(output: &PromptRegistryCompiledContextV3) -> CanonicalPromptSerializerV3 {
    CanonicalPromptSerializerV3 {
        product_profile_digest: output.product_profile.digest(),
        serializer_digest: output.product_profile.base_profile.serializer_digest,
        template_digest: output.product_profile.base_profile.template_digest,
        tool_schema_digest: output.product_profile.base_profile.tool_schema_digest,
        prompt_roles: output
            .selected_deliveries
            .iter()
            .map(|delivery| {
                (
                    delivery.binding.realization_id.clone(),
                    delivery.binding.role,
                )
            })
            .collect(),
    }
}

fn realizations_for(output: &PromptRegistryCompiledContextV3) -> Vec<ContextRealizedItemV2> {
    output
        .selected_deliveries
        .iter()
        .map(|delivery| ContextRealizedItemV2 {
            item_id: delivery.binding.realization_id.clone(),
            role: context_role(delivery.binding.role),
            content: delivery.payload.clone(),
        })
        .collect()
}

#[test]
fn adapter_uses_one_real_serializer_call_and_preserves_exact_tokenized_payload() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let fixture = fixture(&temporary.path().join("registry"));
    let compiled = compile(&fixture, 16_384).expect("original Source V3 compile");
    let serializer = serializer_for(&compiled);
    let serializer_calls = Cell::new(0);
    let tokenizer_calls = Cell::new(0);
    let serialized = record_serialization(
        &compiled.compiled,
        &compiled.product_profile.base_profile,
        id("serialization:adapter"),
        realizations_for(&compiled),
        &CountedSerializer {
            inner: &serializer,
            calls: &serializer_calls,
            wrong_role: false,
        },
        &CountedTokenizer {
            inner: &fixture.adapters,
            calls: &tokenizer_calls,
        },
    )
    .expect("real serializer and tokenizer");
    assert_eq!(serializer_calls.get(), 1);
    assert_eq!(tokenizer_calls.get(), 1);
    assert_eq!(serialized.payload(), compiled.serialized_context.payload());
    assert_eq!(
        serialized.segments(),
        compiled.serialized_context.segments()
    );
    assert_eq!(
        serialized.receipt().serialized_token_count(),
        u64::try_from(serialized.payload().len()).expect("payload length")
    );
    let attachment = build_attachment_with_lineage_v2(
        &compiled.compiled,
        &serialized,
        &compiled.product_profile.base_profile,
        &compiled.admission_lineage,
        id("attachment:adapter"),
    )
    .expect("actual current full-frontier attachment");
    let prepared =
        codex_hepta_context_compiler::source16d_product::prepare_delivery_with_lineage_v2(
            &compiled.compiled,
            &serialized,
            &attachment,
            &compiled.product_profile.base_profile,
            &compiled.admission_lineage,
            id("preparation:adapter"),
        )
        .expect("actual verified preparation exit");
    assert!(!prepared.preparation_digest().is_zero());
    serialized
        .validate_attachment(
            &attachment,
            &compiled.compiled,
            &compiled.product_profile.base_profile,
        )
        .expect("bound Source serialization and shared attachment");
}

#[test]
fn actual_byte_map_with_wrong_role_is_rejected_before_exact_tokenization() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let fixture = fixture(&temporary.path().join("registry"));
    let compiled = compile(&fixture, 16_384).expect("original Source V3 compile");
    let serializer = serializer_for(&compiled);
    let serializer_calls = Cell::new(0);
    let tokenizer_calls = Cell::new(0);
    let error = record_serialization(
        &compiled.compiled,
        &compiled.product_profile.base_profile,
        id("serialization:wrong-role"),
        realizations_for(&compiled),
        &CountedSerializer {
            inner: &serializer,
            calls: &serializer_calls,
            wrong_role: true,
        },
        &CountedTokenizer {
            inner: &fixture.adapters,
            calls: &tokenizer_calls,
        },
    )
    .expect_err("wrong semantic role must not emit a serialization receipt");
    assert_eq!(error, ContextCompilerV2Error::SerializationMismatch);
    assert_eq!(serializer_calls.get(), 1);
    assert_eq!(tokenizer_calls.get(), 0);
}
