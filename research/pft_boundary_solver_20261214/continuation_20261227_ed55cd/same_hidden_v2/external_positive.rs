use pft_same_hidden_boundary::PftVocabularySameHiddenPredictionV1;

// Downstream read access remains available without exposing a constructor.
pub fn read_lengths(prediction: &PftVocabularySameHiddenPredictionV1) -> (usize, usize) {
    (
        prediction.base().logits().len(),
        prediction.corrected().prediction.logits.len(),
    )
}
