use codex_hepta_ndu::NduIterationReceiptV1;
use codex_hepta_ndu::ZQ24ConversionReceiptV1;

// Read all original receipt values through the sealed public accessor API.
fn consume_iteration_v1(receipt: NduIterationReceiptV1) {
    let subject_id = receipt.subject_id().clone();
    let subject_class = receipt.subject_class();
    let objective_digest = receipt.objective_digest();
    let generation = receipt.generation();
    let event_digest = receipt.event_digest();
    let coefficient_digest = receipt.coefficient_digest();
    let iteration = receipt.iteration();
    let predecessor_revision = receipt.predecessor_revision();
    let next_revision = receipt.next_revision();
    let residual_raw = receipt.residual_raw();
    let projection_count = receipt.projection_count();
    let state_digest = receipt.state_digest();
    let solve_input_digest = receipt.solve_input_digest();
    let receipt_digest = receipt.receipt_digest();
    let authority = receipt.authority();
    let _ = (
        subject_id,
        subject_class,
        objective_digest,
        generation,
        event_digest,
        coefficient_digest,
        iteration,
        predecessor_revision,
        next_revision,
        residual_raw,
        projection_count,
        state_digest,
        solve_input_digest,
        receipt_digest,
        authority,
    );
}

// Read all original receipt values through the sealed public accessor API.
fn consume_z_v1(receipt: ZQ24ConversionReceiptV1) {
    let original_z = receipt.original_z().to_vec();
    let q24_raw = receipt.q24_raw().to_vec();
    let maximum_absolute_quantization_error = receipt.maximum_absolute_quantization_error();
    let profile_digest = receipt.profile_digest();
    let source_digest = receipt.source_digest();
    let receipt_digest = receipt.receipt_digest();
    let authority = receipt.authority();
    let _ = (
        original_z,
        q24_raw,
        maximum_absolute_quantization_error,
        profile_digest,
        source_digest,
        receipt_digest,
        authority,
    );
}

#[test]
fn v1_public_receipt_values_remain_readable() {
    let iteration_reader: fn(NduIterationReceiptV1) = consume_iteration_v1;
    let z_reader: fn(ZQ24ConversionReceiptV1) = consume_z_v1;
    let _ = (iteration_reader, z_reader);
}

#[path = "support/source16d_public_api_compat.rs"]
mod source16d;
