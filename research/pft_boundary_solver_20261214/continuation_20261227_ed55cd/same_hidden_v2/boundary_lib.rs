#![allow(dead_code)]
#[path = "source/hepta-agentd/src/pft_vocabulary_shard_adapter.rs"]
mod pft_vocabulary_shard_adapter;
#[path = "source/hepta-agentd/src/pft_vocabulary_feature_adapter.rs"]
mod pft_vocabulary_feature_adapter;
#[path = "source/hepta-agentd/src/pft_vocabulary_same_hidden_adapter.rs"]
mod pft_vocabulary_same_hidden_adapter;
pub use pft_vocabulary_feature_adapter::PftVocabularyFeaturePredictionV1;
pub use pft_vocabulary_same_hidden_adapter::PftVocabularySameHiddenPredictionV1;
