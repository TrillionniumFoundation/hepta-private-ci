//! Frozen-shape research inputs. Labels and expected decisions are not inputs.
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use std::collections::BTreeSet;
use std::path::PathBuf;

pub const PRODUCT_HEAD: &str = "555b6055d7ff17abf1e503821dd95f9839213511";
pub const Q: i64 = 1 << 24;
pub const ROWS: usize = 16;
pub const WIDTH: usize = 12;
pub const MAX_INPUT_Q24: i64 = 349_525;
pub const ROW_TIME_STEP_MICROS: u64 = 160_000;
pub const PAIRS: u64 = 136;
pub const HAR_PROTOCOL_SHA256: &str =
    "8859070a3894b0fd78a80fe44a82280f35550120a46fbc2cad06a2c2eeea868b";
pub const HAR_SEEDS: [u64; 8] = [
    20261223101,
    20261223102,
    20261223103,
    20261223104,
    20261223105,
    20261223106,
    20261223107,
    20261223108,
];
pub const MAX_ACTIVE_NS: u64 = 1_200_000_000_000;
pub const MAX_RSS: u64 = 2 * 1024 * 1024 * 1024;
pub const MAX_OUTPUT: u64 = 128 * 1024 * 1024;
pub const ARMS: [&str; 7] = [
    "frozen",
    "hia_local",
    "reverse_mode",
    "box_lsq",
    "two_sided",
    "last_row",
    "shuffled_credit",
];

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FilePin {
    pub path: PathBuf,
    pub bytes: u64,
    pub sha256: String,
}
impl FilePin {
    pub fn digest(&self) -> Result<Digest32> {
        let value: Digest32 = self.sha256.parse()?;
        ensure!(!value.is_zero(), "zero file digest");
        Ok(value)
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct EncodingFiles {
    pub encoder: FilePin,
    pub tokenizer: FilePin,
    pub normalizer: FilePin,
    pub quantization: FilePin,
    pub preprocessing: FilePin,
    pub adapter: FilePin,
}
impl EncodingFiles {
    pub fn pins(&self) -> [&FilePin; 6] {
        [
            &self.encoder,
            &self.tokenizer,
            &self.normalizer,
            &self.quantization,
            &self.preprocessing,
            &self.adapter,
        ]
    }
    pub fn digests(&self) -> Result<[Digest32; 6]> {
        Ok([
            self.encoder.digest()?,
            self.tokenizer.digest()?,
            self.normalizer.digest()?,
            self.quantization.digest()?,
            self.preprocessing.digest()?,
            self.adapter.digest()?,
        ])
    }
}

/// One curator-frozen profile for all seven arms and eight seeds. This binds
/// actual artifacts; parsing it does not prove that normalization used T1 only.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SharedProfile {
    pub schema: String,
    pub study_id: String,
    pub source_kind: String,
    pub logical_cell_id: String,
    pub protocol_sha256: String,
    pub source_archive_sha256: String,
    pub normalizer_fit_receipt: FilePin,
    pub parameter_producer_source: FilePin,
    pub normalizer_fit_split: String,
    pub shared_across_all_arms_and_seeds: bool,
    pub seeds: Vec<u64>,
    pub owner_valid_from_unix_ms: u64,
    pub owner_expires_unix_ms: u64,
    pub encodings: EncodingFiles,
}
impl SharedProfile {
    pub fn validate(&self) -> Result<()> {
        ensure!(
            self.schema == "hepta.research.har.shared-profile.v1",
            "profile schema"
        );
        ensure!(
            ["artificial_qualification", "har_science"].contains(&self.source_kind.as_str()),
            "declared source kind"
        );
        ensure!(
            self.normalizer_fit_split == "T1" && self.shared_across_all_arms_and_seeds,
            "one shared T1 normalizer required"
        );
        ensure!(
            self.seeds.len() == 8 && self.seeds.iter().copied().collect::<BTreeSet<_>>().len() == 8,
            "eight fixed seeds"
        );
        if self.source_kind == "har_science" {
            ensure!(
                self.protocol_sha256 == HAR_PROTOCOL_SHA256 && self.seeds.as_slice() == HAR_SEEDS,
                "original frozen HAR protocol and seed roster"
            );
        }
        StableId::new(self.study_id.clone())?;
        StableId::new(self.logical_cell_id.clone())?;
        for value in [&self.protocol_sha256, &self.source_archive_sha256] {
            ensure!(!value.parse::<Digest32>()?.is_zero(), "profile identity");
        }
        ensure!(
            self.owner_expires_unix_ms
                .checked_sub(self.owner_valid_from_unix_ms)
                .is_some_and(|span| span > 0 && span <= 72 * 60 * 60 * 1000),
            "one pre-frozen at-most-72h artifact lease"
        );
        self.encodings.digests()?;
        Ok(())
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ClockInput {
    pub boot_id: String,
    pub time_namespace: String,
    pub caller_monotonic_ns: u64,
    pub deadline_monotonic_ns: u64,
    pub remaining_unit_active_ns: u64,
    pub original_expires_unix_ms: u64,
    pub observed_rfc3339: String,
    pub deadline_rfc3339: String,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum Mode {
    TrainBatch,
    OwnedChunk,
    OwnerHeadReadback,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum HeadInput {
    File {
        artifact: FilePin,
    },
    /// Exact prior publication metadata emitted by this entry. The selected
    /// owner is reopened and its original CURRENT checked before copying bytes.
    Owner {
        selection: FilePin,
    },
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Window {
    pub window_id: String,
    pub source_sha256: String,
    pub numeric_le_sha256: String,
    pub values_q24: Vec<i64>,
}
impl Window {
    pub fn validate(&self) -> Result<()> {
        StableId::new(self.window_id.clone())?;
        ensure!(self.window_id.len() <= 128, "window ID bound");
        ensure!(self.values_q24.len() == ROWS * WIDTH, "16 by 12 input");
        ensure!(
            self.values_q24
                .iter()
                .all(|x| (-MAX_INPUT_Q24..=MAX_INPUT_Q24).contains(x)),
            "scientific input bound"
        );
        let bytes: Vec<_> = self
            .values_q24
            .iter()
            .flat_map(|x| x.to_le_bytes())
            .collect();
        ensure!(
            Digest32::of_bytes(&bytes) == self.numeric_le_sha256.parse()?,
            "actual input bytes"
        );
        ensure!(
            !self.source_sha256.parse::<Digest32>()?.is_zero(),
            "source identity"
        );
        Ok(())
    }
    pub fn binding(&self) -> Result<Digest32> {
        Ok(Digest32::of_parts(&[
            b"hepta.research.har.window.v1\0",
            self.window_id.as_bytes(),
            self.source_sha256.parse::<Digest32>()?.as_array(),
            self.numeric_le_sha256.parse::<Digest32>()?.as_array(),
        ]))
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Invocation {
    pub schema: String,
    pub mode: Mode,
    pub unit_id: String,
    pub arm: String,
    pub seed: u64,
    pub learning_generation: u8,
    pub checkpoint_slot: String,
    pub phase: String,
    pub ordinal: u32,
    pub invocation_id: String,
    pub scope_id: String,
    pub run_id: String,
    pub executable_sha256: String,
    pub frozen_source_manifest_sha256: String,
    pub profile: FilePin,
    pub head: HeadInput,
    pub windows: Vec<Window>,
    pub clock: ClockInput,
    pub output_directory: PathBuf,
    pub unit_output_directory: PathBuf,
    pub transport_directory: Option<PathBuf>,
}
impl Invocation {
    pub fn validate(&self) -> Result<()> {
        ensure!(
            self.schema == "hepta.research.har.a2-invocation.v1",
            "invocation schema"
        );
        ensure!(ARMS.contains(&self.arm.as_str()), "fixed arm");
        ensure!(self.learning_generation <= 2, "learning generation");
        for value in [
            &self.unit_id,
            &self.invocation_id,
            &self.scope_id,
            &self.run_id,
            &self.checkpoint_slot,
            &self.phase,
        ] {
            ensure!(value.len() <= 128, "bounded identifier");
            StableId::new(value.clone())?;
        }
        ensure!(
            !self.executable_sha256.parse::<Digest32>()?.is_zero(),
            "executable pin"
        );
        ensure!(
            !self
                .frozen_source_manifest_sha256
                .parse::<Digest32>()?
                .is_zero(),
            "source pin"
        );
        match self.mode {
            Mode::TrainBatch => ensure!(self.windows.len() == 16, "exact batch of sixteen"),
            Mode::OwnedChunk => {
                ensure!(
                    (1..=64).contains(&self.windows.len()),
                    "planned block at most sixty-four"
                );
                let transport = self
                    .transport_directory
                    .as_ref()
                    .ok_or_else(|| anyhow::anyhow!("new private Unix transport root"))?;
                ensure!(
                    transport.is_absolute() && transport.as_os_str().len() <= 72,
                    "bounded original Unix socket path"
                );
            }
            Mode::OwnerHeadReadback => {
                ensure!(
                    self.windows.is_empty() && matches!(self.head, HeadInput::Owner { .. }),
                    "owner readback has no forward"
                );
            }
        }
        let mut seen = BTreeSet::new();
        for row in &self.windows {
            row.validate()?;
            ensure!(
                seen.insert(&row.window_id),
                "duplicate window in invocation"
            );
        }
        ensure!(
            self.output_directory.is_absolute() && self.unit_output_directory.is_absolute(),
            "absolute evidence paths"
        );
        ensure!(
            self.output_directory.parent() == Some(self.unit_output_directory.as_path()),
            "invocation is a new direct child of the original unit output directory"
        );
        Ok(())
    }
}
