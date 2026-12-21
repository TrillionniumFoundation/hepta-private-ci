//! Restore the actual completed temporal source through public verified APIs.
//! The only paired recomputation is the original one-row preparation (two head
//! evaluations); no update permit, publication call or synthetic ACK is used.
use super::*;
use codex_hepta_contracts::AuthorityClock;
use cold_authority::ReadOnlySourceAuthority;
use wire::{hash, require};

pub(super) struct ColdCase {
    pub owner: LearningArtifactOwnerService,
    pub trust: ArtifactOwnerTrustV1,
    pub model: PublishedTemporalActionHeadV1,
    journal: TemporalCreditJournalV1<FileAnchorWitnessStore>,
    bundles: CellParameterBundleOwnerV1,
    parent: RevalidatingCandidate,
    pub authorization: ReadOnlySourceAuthority,
}

fn snapshot(root: &Path, receipt: RegistrySnapshotReceipt) -> PipelineResult<File> {
    wire::existing(&root.join("registries").join(format!("{}-{}.snapshot", receipt.head_digest, receipt.file_digest)))
}
fn payload(root: &Path, manifest: &ValidatedArtifactManifestV2) -> PipelineResult<File> {
    wire::existing(&root.join("payloads").join(format!("{}-{}.bin", manifest.manifest.artifact_id, manifest.manifest.bytes_digest)))
}

impl ColdCase {
    pub fn open(root: &Path, export: &WarmExport, encoder: &CalibratedCellActivationProfileV1) -> PipelineResult<Self> {
        let good = root.join("good");
        let material = FrozenScalarCreditMaterialV1::from_bytes(&wire::bytes(&good.join("material.json"))?)?;
        let inputs: wire_handoff::OriginalInputsWire = wire::read(&good.join("ORIGINAL_PREPARATION.json"))?;
        let inputs = inputs.restore(encoder, &material)?;
        let config = export.owner.restore(&good)?;
        let issued = export.issued.restore()?;
        require(config.root == export.artifact_root && config.now == source_fixture::NOW
            && config.required_current_head.as_ref() == Some(&issued.signed_current_head), "exact retained current owner configuration")?;
        let trust = config.trust.clone();
        let owner = LearningArtifactOwnerService::open(config)?;
        let ack = owner.acknowledged_publication_receipt(&issued)?.ok_or("original publication ACK missing")?;
        require(ack.registry_head_digest == hash(export.ack_head), "original publication ACK head")?;
        let witness = FileAnchorWitnessStore::open(wire::existing(&good.join("training-witness"))?,
            JournalScope { scope_digest: TemporalCreditJournalV1::<FileAnchorWitnessStore>::binding_digest(&inputs.owners)?,
                objective_digest: digest("controlled-temporal-consumer-qualification") }, Generation::new(1)?, 2)?;
        let mut journal = TemporalCreditJournalV1::open(wire::existing(&good.join("training"))?, witness, inputs.owners.clone())?;
        let TemporalCreditStatusV1::Completed { admission, completion } = journal.readback()? else {
            return Err("cold source is not the real completed attempt".into());
        };
        require(admission.material == material && admission.use_digest == hash(export.source_use)
            && completion.to_bytes(&material)? == wire::bytes(&good.join("original-completion.json"))?
            && completion.candidate_payload.as_ref().ok_or("original candidate absent")?.as_slice()
                == wire::bytes(&good.join("original-candidate.heptach1"))?, "original completion and candidate bytes")?;
        let bundles = export.bundles.restore(&material)?;
        let mut authorization = ReadOnlySourceAuthority::new(good.join("source-policy.json"), inputs.owners,
            material.clone(), hash(export.source_use));
        let current = owner.current_registry_view(source_fixture::NOW)?;
        let parent_manifest = inputs.pins.predecessor_closure.first().ok_or("original parent absent")?;
        let loaded = load_pinned_candidate(snapshot(&export.artifact_root, current.receipt())?,
            payload(&export.artifact_root, parent_manifest)?, PinnedCandidateSpec {
                registry_receipt: current.receipt(), manifest: projection(parent_manifest) })?;
        require(loaded.bytes() == material.borrowed_inputs().source_payload, "original trained parent payload")?;
        let mut parent = RevalidatingCandidate::new(loaded);
        // This exact existing API evaluates one baseline and one candidate row.
        // It is preparation of retained material, never another training attempt.
        let prepared = journal.prepare_action_publication(&inputs.handoff, &inputs.samples, inputs.pins)?;
        require(prepared.binding().spec.artifact_digest == hash(export.artifact_digest)
            && prepared.binding().binding_digest == hash(export.binding_digest), "original native model binding")?;
        let model = prepared.load_published(&mut journal, &mut TemporalActionPublicationSourceV1 {
            bundles: &bundles, loaded_parent: &mut parent, authorization: &mut authorization }, &owner, &issued,
            snapshot(&export.artifact_root, current.receipt())?, payload(&export.artifact_root, &issued.admission.validated_manifest)?,
            || Ok(source_fixture::NOW))?;
        require(model.receipt() == &ack && model.attempted_executions() == 0
            && owner.status(source_fixture::NOW).successful_requests == 0 && authorization.denied_model_calls == 0,
            "cold source load performed no execution or publication")?;
        Ok(Self { owner, trust, model, journal, bundles, parent, authorization })
    }
    pub fn with_source<T>(&mut self, run: impl FnOnce(&mut Adapter<'_>, &LearningArtifactOwnerService) -> PipelineResult<T>) -> PipelineResult<T> {
        run(&mut Adapter { model: &mut self.model, journal: &mut self.journal, bundles: &self.bundles,
            parent: &mut self.parent, authorization: &mut self.authorization }, &self.owner)
    }
}

pub(super) struct Adapter<'a> {
    model: &'a mut PublishedTemporalActionHeadV1,
    journal: &'a mut TemporalCreditJournalV1<FileAnchorWitnessStore>,
    bundles: &'a CellParameterBundleOwnerV1,
    parent: &'a mut RevalidatingCandidate,
    authorization: &'a mut ReadOnlySourceAuthority,
}
fn admission(value: &TemporalActionConsumptionAdmissionV1) -> CellHeadShadowAdmissionV1 {
    CellHeadShadowAdmissionV1 { artifact_digest: value.artifact_digest, binding_digest: value.binding_digest,
        request_digest: value.request_digest, source_use_digest: value.source_use_digest, registry_head_digest: value.registry_head_digest,
        registry_witness_digest: value.registry_witness_digest, artifact_owner_trust_digest: value.artifact_owner_trust_digest }
}
impl CurrentCellHeadPolicySourceV1 for Adapter<'_> {
    fn artifact_id(&self) -> &StableId { self.model.artifact_id() }
    fn binding(&self) -> &CellActionHeadBindingV1 { self.model.binding() }
    fn source_use_digest(&self) -> Digest32 { self.model.source_use_digest() }
    fn check_current(&mut self, owner: &LearningArtifactOwnerService, clock: &dyn AuthorityClock) -> CellHeadColdStartResultV1<()> {
        self.model.check_current(self.journal, &mut TemporalActionPublicationSourceV1 { bundles: self.bundles,
            loaded_parent: self.parent, authorization: self.authorization }, owner, || Ok(clock.now_unix_ms()? / 1000))
    }
    fn execute_current(&mut self, owner: &LearningArtifactOwnerService, clock: &dyn AuthorityClock,
        request: &CellActionHeadRequestV1, persist: impl FnOnce(&CellHeadShadowAdmissionV1) -> CellHeadColdStartResultV1<()>)
        -> CellHeadColdStartResultV1<CellHeadCurrentSourceAttemptV1> {
        let value = self.model.execute_current(self.journal, &mut TemporalActionPublicationSourceV1 { bundles: self.bundles,
            loaded_parent: self.parent, authorization: self.authorization }, owner, || Ok(clock.now_unix_ms()? / 1000),
            request, |value| persist(&admission(value)))?;
        Ok(CellHeadCurrentSourceAttemptV1 { admission: admission(&value.admission), numerical: value.numerical,
            source_postcheck: value.source_postcheck.map(|_| ()).map_err(Into::into), artifact_postcheck: value.artifact_postcheck.map(|_| ()),
            elapsed_nanos: value.elapsed_nanos, authority: value.authority })
    }
}
