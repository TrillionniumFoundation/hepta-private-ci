use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::error::Error;
use std::fmt;
const MAGIC: &[u8; 8] = b"HEPTTB01";
const MAX_BYTES: usize = 64 * 1024 * 1024;
const MAX_CELLS: usize = 262_144;

// Derived in private oracle work from frozen .rs.txt original data.
include!("original_fragments/tabular_types.rs");

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TabularPayloadError {
    Bounds,
    Encoding,
    Binding,
    Grid,
    Authority,
    UnsupportedCell,
    NativeBoundary,
}
impl fmt::Display for TabularPayloadError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for TabularPayloadError {}
include!("original_fragments/predict_impl.rs");

mod learned {
    use super::*;
    use std::collections::BTreeMap;
    use std::collections::BTreeSet;
    const MAX_ACTIONS: usize = 128;
    const MAX_SENSORS: usize = 4_096;
    const MAX_QUALIFIED_SAMPLES: usize = 1_000_000;
    #[derive(Debug)]
    enum LearnedOperatorError {
        Arithmetic,
    }
    include!("original_fragments/validator.rs");
    include!("original_fragments/round_ratio.rs");
}
use learned::validate_tabular_artifact;
include!("original_fragments/encoder.rs");
include!("original_fragments/put_id.rs");
