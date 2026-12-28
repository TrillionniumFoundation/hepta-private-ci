use codex_hepta_agentd::PftVocabularyFeaturePredictionV1;
use codex_hepta_agentd::PftVocabularySameHiddenPredictionV1;
use codex_hepta_neuron::PftProducedVocabularyBaseV1;
pub fn read_pair(value: &PftVocabularySameHiddenPredictionV1)
    -> (&PftProducedVocabularyBaseV1, &PftVocabularyFeaturePredictionV1) {
    (value.base(), value.corrected())
}
