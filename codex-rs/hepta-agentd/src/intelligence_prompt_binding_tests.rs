use super::*;

#[test]
fn prompt_conditioned_state_rejects_either_stage_substitution() {
    let neural = Digest32::of_bytes(b"neural");
    let prompt = Digest32::of_bytes(b"prompt");
    let baseline = prompt_conditioned_state_digest_v1(neural, prompt);
    assert_ne!(
        baseline,
        prompt_conditioned_state_digest_v1(Digest32::of_bytes(b"other-neural"), prompt)
    );
    assert_ne!(
        baseline,
        prompt_conditioned_state_digest_v1(neural, Digest32::of_bytes(b"other-prompt"))
    );
}
