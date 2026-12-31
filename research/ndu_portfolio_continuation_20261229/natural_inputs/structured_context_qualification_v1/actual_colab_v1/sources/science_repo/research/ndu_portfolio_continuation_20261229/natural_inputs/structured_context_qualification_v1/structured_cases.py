"""Predeclared bounded structured-context identity qualification; no runtime work."""
SCHEMA = "hepta.structured-context-qualification.v1"
INPUT_SHA256 = "3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b"
STREAM_SHA256 = "0af5e31569a2201604955670763cc9d2197362270e77210195ed8cd623b9c6a3"
PARAMETER_GROUPS = ("input_encoder", "recurrent_or_mlp_body", "output_decoder")
SEEDS = {"image": 3401, "speech": 3402}
DIRECTION_SEEDS = {"image": 3411, "speech": 3421}
STEP_SIZES = (2.0**-10, 2.0**-12)
CLOSE_ATOL = 2e-12
CLOSE_RTOL = 2e-10
FD_ATOL = 2e-8
FD_RTOL = 2e-4
FD_RELATIVE_MAX = .002
HEAD_NORM_MIN = 1e-12
LOSS_DIFFERENCE_EPS_MULTIPLIER = 64
BATCH_POSITION = 0
PROFILE = {
    "image": dict(events=28, valid_events=28, input_width=28, output_size=784,
                  official_train_index=31757, original_row=0),
    "speech": dict(events=64, valid_events=62, input_width=64, output_size=4096,
                   filename="4_george_13.wav", original_row=0, valid_samples=3942),
}
EXPECTED = {
    "image": dict(model_forward_entries=1, stem_forward_entries=1,
        input_projection_entries=13, input_projection_completed=13,
        head_entries=12, head_completed=12, block_entries=618, block_completed=618,
        decoder_entries=68, decoder_completed=68, completed_block_events=672,
        completed_dense_macs=7391744, completed_output_tensor_bytes=426496),
    "speech": dict(model_forward_entries=1, stem_forward_entries=1,
        input_projection_entries=13, input_projection_completed=13,
        head_entries=12, head_completed=12, block_entries=1410, block_completed=1410,
        decoder_entries=138, decoder_completed=138, completed_block_events=1536,
        completed_dense_macs=46088192, completed_output_tensor_bytes=4521984),
}
AUXILIARY = {
    "image": dict(streams=12, advance_input_checks=308, backward_entries=2,
        backward_completed=2, fd_endpoints=8, fd_pairs=4, prefix_records=29,
        stream_attempt_rows=362, appended_failed_rows=2, poison_retries=2,
        reset_completed=1),
    "speech": dict(streams=12, advance_input_checks=704, backward_entries=2,
        backward_completed=2, fd_endpoints=8, fd_pairs=4, prefix_records=65,
        stream_attempt_rows=794, appended_failed_rows=2, poison_retries=2,
        reset_completed=1),
}
RESOURCE = dict(cpu_affinity_count=1, torch_threads=1, torch_interop_threads=1,
    address_space_limit_bytes=16*1024**3, internal_seconds=180,
    scientific_tree_seconds=240, external_seconds=600,
    private_file_max_bytes=4*1024**2, private_total_max_bytes=48*1024**2,
    public_json_max_bytes=4*1024**2, private_files_on_success=16)
