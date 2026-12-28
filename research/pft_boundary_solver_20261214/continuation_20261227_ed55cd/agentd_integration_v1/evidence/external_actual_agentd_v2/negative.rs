use codex_hepta_agentd::PftVocabularyFeaturePredictionV1;
use codex_hepta_agentd::PftVocabularySameHiddenPredictionV1;
use codex_hepta_neuron::PftProducedVocabularyBaseV1;
pub fn mix_two_evaluations(
    base: PftProducedVocabularyBaseV1,
    corrected: PftVocabularyFeaturePredictionV1,
) -> PftVocabularySameHiddenPredictionV1 {
    PftVocabularySameHiddenPredictionV1 { base, corrected }
}
