use super::super::super::PlasticityRuntimeCoreV1;
use super::super::super::PlasticityRuntimeOwnerV1;
use super::*;
use crate::SelfIterationParameterSubmissionV1;
use crate::SelfIterationTerminalJournalV1;
use crate::SelfIterationTopologySubmissionV1;
use codex_hepta_learning_artifacts::IterationEnvelopeV1;
use std::error::Error as StdError;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

pub(super) struct FrozenFixture {
    _daemon: AgentdFixture,
    pub(super) files: RuntimeFiles,
    pub(super) state: Arc<AgentdState>,
    pub(super) owner: Option<PlasticityRuntimeOwnerV1>,
    pub(super) handle: crate::PlasticityRuntimeHandleV1,
    pub(super) core: Arc<Mutex<PlasticityRuntimeCoreV1>>,
    pub(super) parameter: SelfIterationParameterSubmissionV1,
    pub(super) topology: SelfIterationTopologySubmissionV1,
    pub(super) cancellation: CancellationToken,
    _runtime_root: TempDir,
}

pub(super) struct FirstResolutionGate {
    pub(super) entered: tokio::sync::oneshot::Sender<()>,
    pub(super) release: std::sync::mpsc::Receiver<()>,
}

struct BlockingResolver {
    delegate: ConcretePlasticityOwnerEvidenceResolverV1,
    gate: Mutex<Option<FirstResolutionGate>>,
}

impl crate::PlasticityOwnerEvidenceResolverV1 for BlockingResolver {
    fn resolve(
        &self,
        query: &crate::PlasticityOwnerEvidenceQueryV1,
    ) -> Result<crate::VerifiedPlasticityOwnerEvidenceV1, crate::PlasticityOwnerEvidenceErrorV1>
    {
        let gate = self
            .gate
            .lock()
            .map_err(|_| crate::PlasticityOwnerEvidenceErrorV1::Unavailable)?
            .take();
        if let Some(gate) = gate {
            let _ = gate.entered.send(());
            gate.release
                .recv_timeout(std::time::Duration::from_secs(/*secs*/ 10))
                .map_err(|_| crate::PlasticityOwnerEvidenceErrorV1::Unavailable)?;
        }
        crate::PlasticityOwnerEvidenceResolverV1::resolve(&self.delegate, query)
    }
}

impl FrozenFixture {
    pub(super) fn new(
        with_journal: bool,
        gate: Option<FirstResolutionGate>,
        maximum_terminal_records: usize,
    ) -> Result<Self, Box<dyn StdError>> {
        let daemon = AgentdFixture::new();
        let runtime_root = tempfile::tempdir()?;
        let files = runtime_files(runtime_root.path());
        let mut ledger = DurableLedger::create(
            new_file(&files.ledger),
            digest("ledger:binding"),
            /*max_records*/ 32,
        )?;
        ledger.append_qualification(
            Digest32::ZERO,
            ledger_decision(digest("plasticity-objective")),
        )?;
        let sources = build_owner_sources(
            runtime_root.path(),
            &ledger,
            digest("plasticity-objective"),
            digest("selected-artifact:lifetime"),
        );
        let signing = SigningFixture::new();
        let verifier = signing.verifier(sources.objective_digest);
        let mut request = signed_request(&sources, &ledger, &signing, &verifier);
        let mut topology_request = signed_topology_request(&sources, &ledger, &signing, &verifier);
        let wall_now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
        let envelope = IterationEnvelopeV1 {
            envelope_id: id("iteration:frozen-runtime"),
            base_commit: digest("frozen-commit"),
            base_tree: digest("frozen-tree"),
            objective_digest: request.admission.objective_digest,
            grammar_digest: request
                .generator_profile
                .mutation_policy
                .mutation_grammar_digest,
            maximum_files: 4,
            maximum_diff_bytes: 1024,
            maximum_candidates: 4,
            maximum_parallel_sandboxes: 1,
            expiry_unix_seconds: wall_now + 60,
        };
        request.proposal_id =
            crate::parameter_iteration_proposal_id_v1(&envelope, &request.coverage, &request)?;
        topology_request.proposal_id =
            crate::topology_iteration_proposal_id_v1(&envelope, &topology_request)?;
        let parameter = SelfIterationParameterSubmissionV1 {
            envelope: envelope.clone(),
            request,
            deadline_unix_seconds: wall_now + 30,
        };
        let topology = SelfIterationTopologySubmissionV1 {
            envelope,
            request: topology_request,
            deadline_unix_seconds: wall_now + 30,
        };
        let (parameter_writer, parameter_anchor_store) = bootstrap_agentd_plasticity_writer_v1(
            new_file(&files.parameter_registry),
            new_file(&files.parameter_anchor),
            digest("parameter-registry:scope"),
            /*maximum_records*/ 32,
        )?;
        let (topology_writer, topology_anchor_store) = bootstrap_agentd_topology_writer_v1(
            new_file(&files.topology_registry),
            new_file(&files.topology_anchor),
            digest("topology-registry:scope"),
            /*maximum_records*/ 32,
        )?;
        let owner_resolver: Box<dyn crate::PlasticityOwnerEvidenceResolverV1 + Send> = match gate {
            Some(gate) => Box::new(BlockingResolver {
                delegate: resolver(&sources),
                gate: Mutex::new(Some(gate)),
            }),
            None => Box::new(resolver(&sources)),
        };
        let bootstrap = PlasticityRuntimeBootstrapV1::new(
            /*capacity*/ 1,
            sources.artifacts.clone(),
            ledger,
            owner_resolver,
            sources.owner_policy,
            verifier,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
        )?;
        let state = daemon.state();
        let journal = if with_journal {
            Some(SelfIterationTerminalJournalV1::open_for_agent(
                state.identity(),
                maximum_terminal_records,
            )?)
        } else {
            None
        };
        let (handle, owner) = bootstrap.into_channel_with_terminal_journal(journal)?;
        state.attach_plasticity_runtime(handle.clone())?;
        let core = Arc::clone(&owner.core);
        Ok(Self {
            _daemon: daemon,
            files,
            state,
            owner: Some(owner),
            handle,
            core,
            parameter,
            topology,
            cancellation: CancellationToken::new(),
            _runtime_root: runtime_root,
        })
    }

    pub(super) fn start(&mut self) -> tokio::task::JoinHandle<Result<(), crate::AgentdError>> {
        crate::plasticity_runtime::spawn_plasticity_runtime_v1(
            Arc::clone(&self.state),
            self.owner.take(),
            self.cancellation.clone(),
        )
    }

    pub(super) fn proposal_bytes(&self) -> std::io::Result<Vec<Vec<u8>>> {
        [
            &self.files.parameter_registry,
            &self.files.parameter_anchor,
            &self.files.topology_registry,
            &self.files.topology_anchor,
        ]
        .into_iter()
        .map(std::fs::read)
        .collect()
    }
}
