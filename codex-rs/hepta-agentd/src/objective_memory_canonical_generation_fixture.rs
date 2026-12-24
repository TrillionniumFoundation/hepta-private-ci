//! Persistent, fully pinned qualification assets for the actual generation engine.
//! Missing inputs fail this test. This synthetic model is never a hosted-model claim.

use std::collections::BTreeMap;
use std::fs::Metadata;
use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Result;
use codex_extension_api::HostedGenerationSelectionV1;
use codex_extension_api::HostedGenerationTokenizerIdentityV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::GenerationTokenizerArtifactRuntimeV1;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3;
use codex_hepta_context_compiler::canonical_context_text_template_digest_v3;
use codex_hepta_types::Digest32;
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RuntimeInput {
    python: PathBuf,
    python_sha256: String,
    producer: PathBuf,
    runtime_root: PathBuf,
    artifact_root: PathBuf,
    manifest: PathBuf,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SelectionInput {
    provider_id: String,
    model: String,
    revision: String,
    manifest_sha256: String,
    counting_profile_sha256: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Binding {
    schema: String,
    provider_id: String,
    model: String,
    revision: String,
    manifest_sha256: String,
    profile_sha256: String,
    tokenizer_version: String,
    tokenizer_binary_sha256: String,
    vocabulary_sha256: String,
    normalization_sha256: String,
    artifact_owner_sha256: String,
}
#[derive(Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
struct AssetPin {
    bytes: u64,
    sha256: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    qualification_only: bool,
    runtime: RuntimeInput,
    selection: SelectionInput,
    binding: Binding,
    assets: BTreeMap<String, AssetPin>,
}

pub(super) struct GenerationFixture {
    pub(super) runtime: GenerationTokenizerArtifactRuntimeV1,
    pub(super) selection: GenerationTokenizerSelectionV1,
    pub(super) identity: ExactTokenizerIdentityV2,
    pub(super) profile: ContextModelProfileV2,
    binding: Binding,
}

fn physical(value: &Metadata) -> [i128; 11] {
    [
        i128::from(value.dev()),
        i128::from(value.ino()),
        i128::from(value.mode()),
        i128::from(value.nlink()),
        i128::from(value.uid()),
        i128::from(value.gid()),
        i128::from(value.len()),
        i128::from(value.mtime()),
        i128::from(value.mtime_nsec()),
        i128::from(value.ctime()),
        i128::from(value.ctime_nsec()),
    ]
}

fn pinned(path: &Path, maximum: u64, expected: Digest32) -> Result<Vec<u8>> {
    anyhow::ensure!(
        path.is_absolute() && !expected.is_zero(),
        "explicit fixture pin"
    );
    for parent in path.ancestors() {
        anyhow::ensure!(
            !std::fs::symlink_metadata(parent)?.file_type().is_symlink(),
            "fixture path contains a symlink"
        );
    }
    let before = std::fs::symlink_metadata(path)?;
    anyhow::ensure!(
        before.is_file() && before.nlink() == 1 && before.len() > 0 && before.len() <= maximum,
        "fixture input must be an independent bounded file"
    );
    let descriptor = rustix::fs::open(
        path,
        rustix::fs::OFlags::RDONLY
            | rustix::fs::OFlags::CLOEXEC
            | rustix::fs::OFlags::NOFOLLOW
            | rustix::fs::OFlags::NONBLOCK,
        rustix::fs::Mode::empty(),
    )?;
    let mut file = std::fs::File::from(descriptor);
    anyhow::ensure!(
        physical(&file.metadata()?) == physical(&before),
        "fixture open changed"
    );
    let mut bytes = Vec::new();
    file.by_ref().take(maximum + 1).read_to_end(&mut bytes)?;
    anyhow::ensure!(
        bytes.len() as u64 == before.len()
            && physical(&file.metadata()?) == physical(&before)
            && physical(&std::fs::symlink_metadata(path)?) == physical(&before)
            && Digest32::of_bytes(&bytes) == expected,
        "complete fixture pin changed"
    );
    Ok(bytes)
}

fn digest(value: &str) -> Result<Digest32> {
    anyhow::ensure!(
        value.len() == 64
            && value
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "canonical SHA256"
    );
    let result: Digest32 = value.parse()?;
    anyhow::ensure!(!result.is_zero(), "zero fixture SHA256");
    Ok(result)
}

fn host_digest(value: Digest32) -> Result<ModelProviderSha256Digest> {
    super::policy(ModelProviderSha256Digest::parse(value.to_string()))
}

impl GenerationFixture {
    pub(super) fn load() -> Result<Self> {
        let path = PathBuf::from(std::env::var(
            "HEPTA_CANONICAL_GENERATION_QUALIFICATION_INPUT",
        )?);
        let expected = digest(&std::env::var(
            "HEPTA_CANONICAL_GENERATION_QUALIFICATION_SHA256",
        )?)?;
        let input: Input = serde_json::from_slice(&pinned(&path, 16 * 1024, expected)?)?;
        anyhow::ensure!(
            input.schema == "hepta.canonical-generation-qualification-input.v1"
                && input.qualification_only,
            "explicit qualification input"
        );
        let selection = &input.selection;
        let binding = &input.binding;
        anyhow::ensure!(
            selection.provider_id == "qualification-real-engine"
                && selection.model == "synthetic-causal-bpe"
                && selection.revision == "1".repeat(40),
            "the original qualification producer model"
        );
        anyhow::ensure!(
            binding.schema == "hepta.generation-tokenizer-observation.v1"
                && binding.provider_id == selection.provider_id
                && binding.model == selection.model
                && binding.revision == selection.revision
                && binding.manifest_sha256 == selection.manifest_sha256
                && binding.profile_sha256 == selection.counting_profile_sha256,
            "actual engine observation and selected manifest differ"
        );
        let manifest_raw = pinned(
            &input.runtime.manifest,
            16 * 1024,
            digest(&selection.manifest_sha256)?,
        )?;
        let manifest: serde_json::Value = serde_json::from_slice(&manifest_raw)?;
        let assets: BTreeMap<String, AssetPin> =
            serde_json::from_value(manifest["assets"].clone())?;
        anyhow::ensure!(
            input.assets == assets
                && assets.keys().map(String::as_str).collect::<Vec<_>>()
                    == ["config.json", "tokenizer.json", "tokenizer_config.json"],
            "complete original three-asset population"
        );
        anyhow::ensure!(
            manifest["provider_id"] == selection.provider_id
                && manifest["model"] == selection.model
                && manifest["revision"] == selection.revision
                && manifest["vocabulary_sha256"] == binding.vocabulary_sha256
                && manifest["normalization_sha256"] == binding.normalization_sha256,
            "manifest and complete engine observation differ"
        );
        for (name, pin) in &assets {
            let bytes = pinned(
                &input.runtime.artifact_root.join(name),
                4 * 1024 * 1024,
                digest(&pin.sha256)?,
            )?;
            anyhow::ensure!(bytes.len() as u64 == pin.bytes, "asset length changed");
        }
        digest(&binding.artifact_owner_sha256)?;
        let identity = ExactTokenizerIdentityV2::new(
            &selection.provider_id,
            &selection.model,
            &binding.tokenizer_version,
            digest(&binding.tokenizer_binary_sha256)?,
            digest(&binding.vocabulary_sha256)?,
            digest(&binding.normalization_sha256)?,
        )?;
        let profile = ContextModelProfileV2 {
            model_digest: Digest32::of_bytes(
                b"qualification.synthetic-causal-bpe.explicit-model.v1",
            ),
            provider_id_digest: Digest32::of_bytes(selection.provider_id.as_bytes()),
            provider_model_digest: Digest32::of_bytes(selection.model.as_bytes()),
            tokenizer_digest: identity.identity_digest(),
            serializer_digest: canonical_context_text_serializer_digest_v3(),
            template_digest: canonical_context_text_template_digest_v3(),
            tool_schema_digest: Digest32::of_bytes(b"qualification.explicit-empty-tools"),
            maximum_context_tokens: 65_536,
        };
        let runtime = GenerationTokenizerArtifactRuntimeV1 {
            python: input.runtime.python,
            python_sha256: digest(&input.runtime.python_sha256)?,
            producer: input.runtime.producer,
            runtime_root: input.runtime.runtime_root,
            artifact_root: input.runtime.artifact_root,
            manifest: input.runtime.manifest,
        };
        let selection = GenerationTokenizerSelectionV1 {
            provider_id: selection.provider_id.clone(),
            model: selection.model.clone(),
            revision: selection.revision.clone(),
            manifest_sha256: digest(&selection.manifest_sha256)?,
            counting_profile_sha256: digest(&selection.counting_profile_sha256)?,
        };
        Ok(Self {
            runtime,
            selection,
            identity,
            profile,
            binding: input.binding,
        })
    }

    pub(super) fn host_selection(&self) -> Result<HostedGenerationSelectionV1> {
        let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        Ok(HostedGenerationSelectionV1 {
            provider_id: self.selection.provider_id.clone(),
            model: self.selection.model.clone(),
            purpose: ModelProviderRequestKind::Turn,
            encoding: HostedModelRequestEncodingV1::ResponsesJson,
            revision: self.selection.revision.clone(),
            manifest_sha256: host_digest(self.selection.manifest_sha256)?,
            counting_profile_sha256: host_digest(self.selection.counting_profile_sha256)?,
            model_profile_sha256: host_digest(self.profile.digest())?,
            tokenizer: HostedGenerationTokenizerIdentityV1 {
                provider_id: self.selection.provider_id.clone(),
                model: self.selection.model.clone(),
                tokenizer_version: self.binding.tokenizer_version.clone(),
                tokenizer_binary_sha256: host_digest(digest(
                    &self.binding.tokenizer_binary_sha256,
                )?)?,
                vocabulary_sha256: host_digest(digest(&self.binding.vocabulary_sha256)?)?,
                normalization_policy_sha256: host_digest(digest(
                    &self.binding.normalization_sha256,
                )?)?,
                identity_sha256: host_digest(self.identity.identity_digest())?,
            },
            expires_unix_ms: now
                .checked_add(60_000)
                .ok_or_else(|| anyhow::anyhow!("clock overflow"))?,
        })
    }
}
