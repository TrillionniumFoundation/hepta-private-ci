use super::*;
use pretty_assertions::assert_eq;

fn realization(index: usize, content: Vec<u8>) -> ContextRealizedItemV2 {
    ContextRealizedItemV2 {
        item_id: StableId::new(format!("item:{index}")).expect("bounded fixture identifier"),
        role: ContextRoleV2::UntrustedEvidence,
        content,
    }
}

#[test]
fn text_bundle_preserves_the_original_sixteen_mib_aggregate_limit() {
    let items = (0..16)
        .map(|index| realization(index, vec![b'a'; MAX_CONTEXT_ITEM_BYTES_V2]))
        .collect::<Vec<_>>();
    let (payload, segments) = build_text_bundle(&items[..15]).expect("bounded aggregate");
    assert!(payload.len() > 15 * MAX_CONTEXT_ITEM_BYTES_V2);
    assert!(payload.len() < MAX_SERIALIZED_PAYLOAD_BYTES_V2);
    assert_eq!(segments.len(), 31);
    assert_eq!(
        build_text_bundle(&items),
        Err(ProviderRequestProofErrorV2::Context(
            ContextCompilerV2Error::SerializedPayloadTooLarge,
        )),
    );
}

#[test]
fn text_bundle_retains_oversize_empty_and_utf8_error_order() {
    let oversized = realization(0, vec![0xff; MAX_CONTEXT_ITEM_BYTES_V2 + 1]);
    assert_eq!(
        build_text_bundle(&[oversized]),
        Err(ProviderRequestProofErrorV2::Context(
            ContextCompilerV2Error::RealizedContentTooLarge("item:0".to_owned()),
        )),
    );
    assert_eq!(
        build_text_bundle(&[realization(0, Vec::new())]),
        Err(ProviderRequestProofErrorV2::InvalidSegment),
    );
    for content in [vec![0xe0, 0xa0], vec![0xed, 0xa0, 0x80], vec![0x80]] {
        assert_eq!(
            build_text_bundle(&[realization(0, content)]),
            Err(ProviderRequestProofErrorV2::InvalidText("context_item")),
        );
    }
}
