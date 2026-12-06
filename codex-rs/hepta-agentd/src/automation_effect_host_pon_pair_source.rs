//! Closed source sets for the retained native Chain qualification selectors.
//! Build provenance is independently checked by the paired CI runner. These
//! checks do not turn an environment variable into proof of a source build.
use std::io;

pub(super) enum ChainSourceSet {
    Delivery,
    ContextEnvironment,
}

impl ChainSourceSet {
    pub(super) fn require_source(&self, source: &str) -> io::Result<()> {
        let allowed = match self {
            Self::Delivery => source == "376676974c537064b65b5507cbee2e2c7de00c91",
            Self::ContextEnvironment => matches!(
                source,
                "4fd3705d86bd8a7b44cd87917e07df5b7b854130"
                    | "642b8d88e0b6b84e7f6a52352d5040f9dbc6f4bd"
                    | "df717d7fb21a368cb5b4a240ef6221eaba977bc9"
                    | "45fbc027cd3d6e89a2792dca73e36a70eae42cfd"
            ),
        };
        if !allowed {
            return Err(io::Error::other("missing exact Chain source identity"));
        }
        Ok(())
    }
}

#[path = "automation_effect_host_pon_pair_source_tests.rs"]
mod tests;
