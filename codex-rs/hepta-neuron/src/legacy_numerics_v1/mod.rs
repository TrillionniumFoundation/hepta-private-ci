//! Original source numerical and journal profile with its original V2 identity.
//!
//! The current crate-root numerical profile uses length-framed configuration
//! identities and keeps its independent checkpoint and split-state behavior.
//! Historical checkpoints and HPTNGV03 journals belong to the profile that
//! created them. This explicit namespace preserves original replay; it does
//! not convert checkpoints, publish production state, or grant effect authority.

pub mod diagonal_ssm_shadow;
pub mod gated_journal_v3;
pub mod gated_sparse_v3;
pub mod low_rank_min_gru_shadow;
pub mod population_v2;

pub use diagonal_ssm_shadow::DiagonalSsmCheckpointV1;
pub use diagonal_ssm_shadow::DiagonalSsmConfigV1;
pub use diagonal_ssm_shadow::DiagonalSsmErrorV1;
pub use diagonal_ssm_shadow::DiagonalSsmReceiptV1;
pub use diagonal_ssm_shadow::PreparedDiagonalSsmConfigV1;
pub use diagonal_ssm_shadow::diagonal_ssm_tick_v1;
pub use diagonal_ssm_shadow::replay_diagonal_ssm_v1;
pub use gated_journal_v3::GatedJournalErrorV3;
pub use gated_journal_v3::GatedSparseJournalV3;
pub use gated_sparse_v3::GatedSparseCheckpointV3;
pub use gated_sparse_v3::GatedSparseConfigV3;
pub use gated_sparse_v3::GatedSparseErrorV3;
pub use gated_sparse_v3::GatedSparseSignalReceiptV3;
pub use gated_sparse_v3::PreparedGatedSparseConfigV3;
pub use gated_sparse_v3::TemporalGateV3;
pub use gated_sparse_v3::gated_sparse_tick_v3;
pub use gated_sparse_v3::replay_gated_sparse_v3;
pub use low_rank_min_gru_shadow::LowRankMinGruCheckpointV1;
pub use low_rank_min_gru_shadow::LowRankMinGruConfigV1;
pub use low_rank_min_gru_shadow::LowRankMinGruErrorV1;
pub use low_rank_min_gru_shadow::LowRankMinGruReceiptV1;
pub use low_rank_min_gru_shadow::PreparedLowRankMinGruConfigV1;
pub use low_rank_min_gru_shadow::low_rank_min_gru_tick_v1;
pub use low_rank_min_gru_shadow::replay_low_rank_min_gru_v1;
pub use population_v2::ActivationPopulationV2;
pub use population_v2::PopulationSparseCheckpointV2;
pub use population_v2::PopulationSparseConfigV2;
pub use population_v2::PopulationSparseError;
pub use population_v2::PopulationSparseSignalReceiptV2;
pub use population_v2::PopulationSparseTickV2;
pub use population_v2::PreparedPopulationSparseConfigV2;
pub use population_v2::TemporalProjectionEdgeV2;
pub use population_v2::population_sparse_tick_v2;
