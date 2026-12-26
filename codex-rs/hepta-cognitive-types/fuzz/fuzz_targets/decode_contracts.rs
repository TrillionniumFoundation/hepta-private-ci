#![no_main]

use codex_hepta_cognitive_types::contract::Validated;
use codex_hepta_cognitive_types::hnmf::CrossModalBindingV1;
use codex_hepta_cognitive_types::hnmf::MemoryEventV1;
use codex_hepta_cognitive_types::hnmf::ModalitySpanRefV1;
use codex_hepta_cognitive_types::hnmf_learning::EngramNodeV1;
use codex_hepta_cognitive_types::hnmf_learning::ForgetPropagationReceiptV1;
use codex_hepta_cognitive_types::hnmf_learning::MemoryCueV1;
use codex_hepta_cognitive_types::hnmf_learning::OutcomeSignalV1;
use codex_hepta_cognitive_types::hnmf_learning::PlasticityBatchV1;
use codex_hepta_cognitive_types::hnmf_learning::RecallPacketV1;
use codex_hepta_cognitive_types::hnmf_learning::ReplaySelectionReceiptV1;
use codex_hepta_cognitive_types::hnmf_learning::SynapseV1;
use codex_hepta_cognitive_types::hnmf_learning::TopologyProposalV1;
use codex_hepta_cognitive_types::wire::CognitiveContractV1;
use codex_hepta_cognitive_types::wire::canonical_contract_digest_bound_v1;
use codex_hepta_cognitive_types::wire::canonical_contract_digest_v1;
use codex_hepta_cognitive_types::wire::decode_wire_v1;
use codex_hepta_cognitive_types::wire::encode_wire_v1;
use libfuzzer_sys::fuzz_target;

fn check<T: CognitiveContractV1>(data: &[u8]) {
    if let Ok(value) = decode_wire_v1::<T>(data) {
        let value = Validated::from_cognitive_contract(value)
            .expect("decoded contract remains structurally valid");
        let encoded = encode_wire_v1(value.as_inner()).expect("accepted input must re-encode");
        assert_eq!(
            encoded.as_slice(),
            data,
            "accepted bytes must already be canonical"
        );
        let again = decode_wire_v1::<T>(&encoded).expect("canonical roundtrip");
        assert!(&again == value.as_inner(), "roundtrip changed semantics");
        assert_eq!(
            canonical_contract_digest_v1(value.as_inner()).expect("frozen digest"),
            canonical_contract_digest_v1(&again).expect("roundtrip frozen digest"),
        );
        assert_eq!(
            canonical_contract_digest_bound_v1(value.as_inner()).expect("bound digest"),
            canonical_contract_digest_bound_v1(&again).expect("roundtrip bound digest"),
        );
    }
}

fuzz_target!(|data: &[u8]| {
    check::<ModalitySpanRefV1>(data);
    check::<MemoryEventV1>(data);
    check::<CrossModalBindingV1>(data);
    check::<EngramNodeV1>(data);
    check::<SynapseV1>(data);
    check::<MemoryCueV1>(data);
    check::<RecallPacketV1>(data);
    check::<OutcomeSignalV1>(data);
    check::<ReplaySelectionReceiptV1>(data);
    check::<PlasticityBatchV1>(data);
    check::<TopologyProposalV1>(data);
    check::<ForgetPropagationReceiptV1>(data);
});
