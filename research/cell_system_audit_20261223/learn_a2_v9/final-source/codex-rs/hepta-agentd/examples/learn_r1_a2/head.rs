//! Exact original JSON bytes, actual decoder identity, and a separate numerical
//! audit projection. The projection never replaces the original head decoder.
use super::contract::FilePin;
use super::contract::Q;
use super::contract::SharedProfile;
use super::contract::WIDTH;
use super::files;
use super::ledger::Ledger;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Document {
    schema: String,
    cell_id: String,
    encoder_digest: String,
    tokenizer_digest: String,
    normalizer_digest: String,
    quantization_digest: String,
    preprocessing_digest: String,
    adapter_digest: String,
    modality: String,
    attention: String,
    query_q24: Vec<i64>,
    key_q24: Vec<i64>,
    value_q24: Vec<i64>,
    local_q24: Vec<i64>,
    bias_q24: i64,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Identity {
    pub json_sha256: String,
    pub json_bytes: u64,
    pub sequence_head_digest: String,
    pub numeric_49_i64_le_sha256: String,
    pub qk24_sha256: String,
    pub logical_cell_id: String,
    pub source_encoding_digests: [String; 6],
}
pub struct Head {
    pub loaded: LoadedSequenceHeadV1,
    pub bytes: Vec<u8>,
    pub identity: Identity,
}
impl Head {
    pub fn load(pin: &FilePin, profile: &SharedProfile, ledger: &mut Ledger) -> Result<Self> {
        // Read and retain the exact input first, then call the original public
        // file decoder on an immutable create-only copy. Both reads are charged.
        let bytes = files::read(pin, 65_536)?;
        ledger.account_read(bytes.len() as u64, 0)?;
        Self::from_owned_bytes(bytes, profile, ledger)
    }
    pub fn from_owned_bytes(
        bytes: Vec<u8>,
        profile: &SharedProfile,
        ledger: &mut Ledger,
    ) -> Result<Self> {
        ensure!(bytes.len() <= 65_536, "original artifact bound");
        let pin = files::create(&ledger.root().join("SELECTED_HEAD.bytes"), &bytes, 65_536)?;
        ledger.begin_head_decode()?;
        let loaded = LoadedSequenceHeadV1::load(File::open(&pin.path)?, pin.digest()?)?;
        ledger.account_read(bytes.len() as u64, 1)?;
        let document: Document = serde_json::from_slice(&bytes)?;
        ensure!(
            document.schema == "hepta.sequence-reader.head.v1"
                && document.cell_id == profile.logical_cell_id
                && document.modality == "multimodal"
                && document.attention == "causal",
            "fixed head metadata"
        );
        let actual = [
            document.encoder_digest,
            document.tokenizer_digest,
            document.normalizer_digest,
            document.quantization_digest,
            document.preprocessing_digest,
            document.adapter_digest,
        ];
        let expected = profile.encodings.digests()?.map(|x| x.to_string());
        ensure!(actual == expected, "globally shared six encodings");
        let arrays = [
            document.query_q24,
            document.key_q24,
            document.value_q24,
            document.local_q24,
        ];
        ensure!(
            arrays
                .iter()
                .all(|a| a.len() == WIDTH && a.iter().all(|x| (-Q..=Q).contains(x))),
            "fixed forty-eight coefficient domain"
        );
        if profile.source_kind == "har_science" {
            ensure!(
                arrays[..2]
                    .iter()
                    .flatten()
                    .all(|value| *value == Q / 2 || *value == -Q / 2),
                "original frozen HAR Q/K magnitude; per-seed immutable signs checked by A3"
            );
        }
        ensure!(
            (Q / 4..=3 * Q / 4).contains(&document.bias_q24),
            "scientific bias domain"
        );
        let numeric: Vec<u8> = arrays
            .iter()
            .flat_map(|a| a.iter().copied())
            .chain(std::iter::once(document.bias_q24))
            .flat_map(i64::to_le_bytes)
            .collect();
        ensure!(numeric.len() == 49 * 8, "numeric order Q K V local bias");
        let identity = Identity {
            json_sha256: pin.sha256,
            json_bytes: bytes.len() as u64,
            sequence_head_digest: loaded.head().digest().to_string(),
            numeric_49_i64_le_sha256: Digest32::of_bytes(&numeric).to_string(),
            qk24_sha256: Digest32::of_bytes(&numeric[..24 * 8]).to_string(),
            logical_cell_id: profile.logical_cell_id.clone(),
            source_encoding_digests: actual,
        };
        files::json(
            &ledger.root().join("HEAD_IDENTITIES.json"),
            &identity,
            16_384,
        )?;
        Ok(Self {
            loaded,
            bytes,
            identity,
        })
    }
}
