use codex_hepta_neuron::PftProducedVocabularyBaseV1;
use pft_same_hidden_boundary::PftVocabularyFeaturePredictionV1;
use pft_same_hidden_boundary::PftVocabularySameHiddenPredictionV1;

// Inputs may be legitimate products of different hidden rows. A downstream
// safe Rust caller must be unable to assemble them into a combined prediction.
pub fn mix_rows(
    base: PftProducedVocabularyBaseV1,
    corrected: PftVocabularyFeaturePredictionV1,
) -> PftVocabularySameHiddenPredictionV1 {
    PftVocabularySameHiddenPredictionV1 { base, corrected }
}
