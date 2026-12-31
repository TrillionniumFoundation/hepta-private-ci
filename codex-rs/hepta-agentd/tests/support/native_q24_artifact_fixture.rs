//! Actual selected full-V2 parameter, bundle and published-head owners.
use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use crate::TestResult;
use crate::cell_support::{self, digest, id};
use crate::q24_publication::{self as publication, Q, LIVE_MS, milliseconds};
use crate::selection_support::SelectionFixture;
use crate::support::PublicationFixture;

pub struct Q24Artifacts {
    pub publication: PublicationFixture,
    pub artifacts: LearningArtifactOwnerService,
    pub bundles: CellParameterBundleOwnerV1,
    pub head: LoadedPublishedCellHeadV1,
    pub candidate: CellHeadRidgeCandidateV1,
    pub base: NativeQ24AffineV1,
    pub adapter: NativeQ24AffineV1,
    pub base_manifest: ValidatedArtifactManifestV2,
    pub adapter_manifest: ValidatedArtifactManifestV2,
    pub head_manifest: ValidatedArtifactManifestV2,
    pub selector: SelectionFixture,
    pub base_selection: SignedArtifactSelectionV1,
    pub adapter_selection: SignedArtifactSelectionV1,
    pub created_at: u64,
}

impl Q24Artifacts {
    pub fn new(width: usize) -> TestResult<Self> {
        Self::with_lifetimes(width, [LIVE_MS; 3])
    }

    pub fn with_lifetimes(width: usize, lifetimes: [u64; 3]) -> TestResult<Self> {
        let mut weights = vec![Q / 1024; width];
        let mut second = vec![0; width];
        second[0] = Q / 2;
        second[width - 1] += Q;
        weights.extend(second);
        let base = NativeQ24AffineV1::new(NativeQ24AffineRoleV1::Base, width, /*output_width*/ 2,
            weights, vec![Q / 8, -Q / 16])?;
        let adapter = NativeQ24AffineV1::new(NativeQ24AffineRoleV1::Adapter, /*input_width*/ 2, /*output_width*/ 1,
            vec![Q, Q / 2], vec![Q / 16])?;
        Self::with_parameters(base, adapter, lifetimes)
    }

    fn with_parameters(base: NativeQ24AffineV1, adapter: NativeQ24AffineV1, lifetimes: [u64; 3]) -> TestResult<Self> {
        let now = milliseconds()?;
        let (publication, mut artifacts) = publication::live_publication(now)?;
        let base_manifest = publication::parameters(&publication, &mut artifacts, "base", &base, now, now + lifetimes[0])?;
        let adapter_manifest = publication::parameters(&publication, &mut artifacts, "adapter", &adapter, now, now + lifetimes[1])?;
        let encoder = native_q24_encoder_digest_v1(&base, &adapter)?;
        let source = publication::initial_head(encoder)?;
        let (candidate, head_manifest) = publication::publish_head(&publication, &mut artifacts, &source, now, now + lifetimes[2])?;
        let mut bundles = CellParameterBundleOwnerV1::new(digest("fixture:q24-bundle-scope"))?;
        publication::append_bundle(&mut bundles, candidate.head(), &base_manifest, &adapter_manifest, &head_manifest)?;
        let files = publication.files_for_payload_at(&artifacts, &head_manifest.manifest.artifact_id,
            head_manifest.manifest.bytes_digest, now);
        let head = LoadedPublishedCellHeadV1::load(&artifacts, files.0, files.1,
            head_manifest.clone(), &cell_support::source(), now)?;
        let mut selector = SelectionFixture::new(&publication.config.trust);
        selector.trust.selectors[0].expires_at = now + LIVE_MS;
        selector.verifier = ArtifactSelectionVerifierV1::new(selector.trust.clone(), &publication.config.trust)?;
        let base_selection = selector.sign(&artifacts, &base_manifest.manifest.artifact_id, now, now + LIVE_MS);
        let adapter_selection = selector.sign(&artifacts, &adapter_manifest.manifest.artifact_id, now, now + LIVE_MS);
        Ok(Self { publication, artifacts, bundles, head, candidate, base, adapter, base_manifest,
            adapter_manifest, head_manifest, selector, base_selection, adapter_selection, created_at: now })
    }

    pub fn selections(&self) -> NativeQ24EncoderSelectionsV1<'_> {
        NativeQ24EncoderSelectionsV1 {
            base: (&self.selector.verifier, &self.base_selection),
            adapter: (&self.selector.verifier, &self.adapter_selection),
        }
    }

    pub fn load(&mut self) -> TestResult<LoadedNativeQ24EncoderV1> {
        let now = milliseconds()?;
        let base_files = self.publication.files_for_payload_at(&self.artifacts,
            &self.base_manifest.manifest.artifact_id, self.base.payload_digest(), now);
        let adapter_files = self.publication.files_for_payload_at(&self.artifacts,
            &self.adapter_manifest.manifest.artifact_id, self.adapter.payload_digest(), now);
        Ok(LoadedNativeQ24EncoderV1::load(&self.artifacts, &self.bundles, &mut self.head,
            NativeQ24EncoderSelectionsV1 {
                base: (&self.selector.verifier, &self.base_selection),
                adapter: (&self.selector.verifier, &self.adapter_selection),
            }, base_files, adapter_files, now)?)
    }

    pub fn session<'a>(&'a mut self, loaded: &'a mut LoadedNativeQ24EncoderV1) -> CurrentNativeQ24EncoderV1<'a> {
        loaded.session(&self.artifacts, &self.bundles, &mut self.head, NativeQ24EncoderSelectionsV1 {
            base: (&self.selector.verifier, &self.base_selection),
            adapter: (&self.selector.verifier, &self.adapter_selection),
        })
    }

    pub fn contract(&mut self) -> TestResult<HeadLearningContractV1> {
        let record = PreparedCellHeadSemanticRecordV1::declare(&self.artifacts, &self.bundles,
            &mut self.head, id("fixture:producer"), vec![id("left"), id("right")], Q, milliseconds()?)?;
        Ok(record.contract().clone())
    }

    pub fn renew_selections(&mut self) -> TestResult<()> {
        let now = milliseconds()?;
        self.base_selection = self.selector.sign(&self.artifacts, &self.base_manifest.manifest.artifact_id,
            now, self.created_at + LIVE_MS);
        self.adapter_selection = self.selector.sign(&self.artifacts, &self.adapter_manifest.manifest.artifact_id,
            now, self.created_at + LIVE_MS);
        Ok(())
    }

    pub fn advance_head(&mut self) -> TestResult<()> {
        let now = milliseconds()?;
        let source = self.candidate.head().clone();
        let (candidate, manifest) = publication::publish_head(&self.publication, &mut self.artifacts, &source, now, now + LIVE_MS)?;
        publication::append_bundle(&mut self.bundles, candidate.head(), &self.base_manifest,
            &self.adapter_manifest, &manifest)?;
        let files = self.publication.files_for_payload_at(&self.artifacts, &manifest.manifest.artifact_id,
            manifest.manifest.bytes_digest, now);
        self.head = LoadedPublishedCellHeadV1::load(&self.artifacts, files.0, files.1,
            manifest.clone(), &cell_support::source(), now)?;
        self.head_manifest = manifest;
        self.candidate = candidate;
        self.renew_selections()
    }

    pub fn withdraw(&mut self, dataset: Digest32) -> TestResult<()> {
        let mut withdrawals = self.artifacts.withdrawal_registry().clone();
        withdrawals.append(DatasetWithdrawalNoticeV1 {
            notice_id: id("fixture:q24-withdrawal"), dataset_digest: dataset,
            source_tombstone_digest: digest("fixture:q24-tombstone"),
            authority_id: id("fixture:q24-source-owner"),
            credential_chain_digest: digest("fixture:q24-source-credential"),
            signing_key_digest: digest("fixture:q24-source-key"), authority_epoch: 1,
            issued_at: milliseconds()?,
        })?;
        self.artifacts.install_withdrawal_frontier(withdrawals)?;
        Ok(())
    }
}
