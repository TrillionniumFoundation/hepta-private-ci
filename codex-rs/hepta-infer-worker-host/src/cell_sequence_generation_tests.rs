//! Linux fixture support: real Cell journals, the existing Unix feature owner,
//! and real Q24 Reader arithmetic. The generation backend below is a declared
//! finite scalar ModelDriver fixture, not an audio or multimodal deployment.
use super::*;
use crate::model_worker as mw;
use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationCompletionModelV1;
use codex_hepta_ndu::GenerationCompletionStateV1;
use codex_hepta_ndu::GenerationEmissionV1;
use codex_hepta_ndu::GenerationExecutionConfigV1;
use codex_hepta_ndu::GenerationExecutionPhaseV1;
use codex_hepta_ndu::GenerationOutcomeV1;
use codex_hepta_ndu::GenerationRefinementV1;
use codex_hepta_ndu::GenerationUtilityV1;
use codex_hepta_neuron::CellOwnerJournalReadbackV1;
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::rc::Rc;
use std::str::FromStr;

#[path = "cell_sequence_generation_cases.rs"]
mod cases;

#[path = "native_generation_binding_tests.rs"]
mod native_binding;

struct CellFixture {
    host: Host,
    base: SequenceReaderProviderV1,
    specs: Vec<CellJournalPartitionV1>,
    input: CellStepInputV1,
    receipt: codex_hepta_neuron::CellDecisionReceiptV1,
}

async fn committed_cell(late: bool) -> issuer::Result<CellFixture> {
    let mut host = Host::new(unix_ms()? + 60_000);
    let base = reader(host.context.deadline_unix_ms);
    let cell_reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(5, 0)?,
        d("source-frontier"),
    )?;
    let specs = table(&cell_reader);
    let input = input(&cell_reader, &specs);
    let mut run = open_run(&host, specs.clone())?;
    let prepared = ready(&run, &cell_reader, input.clone())?;
    bind_context(&mut host, &prepared);
    let plan = cell_reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let mut count = 0;
    let receipt = caller
        .dispatch_prepared_cell(
            &mut run,
            CellSequenceDispatchV1 {
                reader: &cell_reader,
                context: &host.context,
                control: &mut control,
                attempt_file: attempt_file(&host)?,
                resources: NeuronHostResourceSampleV1::default(),
                prepared,
            },
            || {
                count += 1;
                match count {
                    1 => 100,
                    2 => 120,
                    _ => {
                        if late {
                            input.deadline_micros + 1
                        } else {
                            140
                        }
                    }
                }
            },
        )
        .await?;
    server.await??;
    drop(run);
    drop(caller);
    drop(control);
    Ok(CellFixture {
        host,
        base,
        specs,
        input,
        receipt,
    })
}

fn cell_reader(f: &CellFixture) -> issuer::Result<CellSequenceReaderV1<'_>> {
    Ok(CellSequenceReaderV1::bind(
        &f.base,
        CellSequenceReadoutV1::new(5, 0)?,
        d("source-frontier"),
    )?)
}

fn view(f: &CellFixture) -> issuer::Result<CellOwnerJournalReadbackV1<FileAnchorWitnessStore>> {
    let witness_file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(f.host.root.path().join("cell-witness"))?;
    let witness = FileAnchorWitnessStore::open(
        witness_file,
        JournalScope {
            scope_digest: d("fixture complete population"),
            objective_digest: d("fixture population owner"),
        },
        Generation::new(1)?,
        128,
    )?;
    Ok(CellOwnerJournalReadbackV1::open(
        File::open(f.host.root.path().join("cell-journal"))?,
        witness,
        f.specs.clone(),
        128,
    )?)
}

fn binding(
    f: &CellFixture,
    v: &CellOwnerJournalReadbackV1<FileAnchorWitnessStore>,
) -> issuer::Result<crate::GenerationCellObservationV1> {
    Ok(crate::GenerationCellObservationV1::from_cell_sequence(
        v,
        &cell_reader(f)?,
        &f.specs[0].definition,
        &f.input,
    )?)
}

fn all_cell_bytes(f: &CellFixture) -> issuer::Result<Vec<Vec<u8>>> {
    ["cell-journal", "cell-witness", "control", "metrics"]
        .iter()
        .map(|name| Ok(fs::read(f.host.root.path().join(name))?))
        .collect()
}

#[derive(Default)]
struct Artifacts {
    calls: usize,
    outputs: BTreeMap<String, Vec<u8>>,
}

struct ScalarDriver {
    body: Vec<u8>,
    store: Rc<RefCell<Artifacts>>,
    status: mw::ExecutionStatus,
}
impl mw::ModelDriver for ScalarDriver {
    fn load(&mut self, _: &mw::ModelManifest) -> Result<mw::DriverModelHandle, mw::Error> {
        Ok(mw::DriverModelHandle {
            opaque_id: "cell-scalar-fixture".into(),
            observed_memory_bytes: 16,
        })
    }
    fn run(
        &mut self,
        _: &mw::DriverModelHandle,
        request: &mw::WorkerRequest,
    ) -> Result<mw::DriverRunObservation, mw::Error> {
        if request.payload_digest != Digest32::of_bytes(&self.body).to_string() {
            return Err(mw::Error::PayloadMismatch);
        }
        let word: [u8; 8] = self
            .body
            .get(52..60)
            .ok_or(mw::Error::FeatureContract)?
            .try_into()
            .map_err(|_| mw::Error::FeatureContract)?;
        let value = 3 * (i64::from_be_bytes(word) >> 24) + 2;
        let bytes = value.to_le_bytes().to_vec();
        let digest = Digest32::of_bytes(&bytes).to_string();
        let mut store = self.store.borrow_mut();
        store.calls += 1;
        store.outputs.insert(digest.clone(), bytes);
        Ok(mw::DriverRunObservation {
            terminal_observed: self.status != mw::ExecutionStatus::Indeterminate,
            succeeded: self.status == mw::ExecutionStatus::Succeeded,
            output_digest: Some(digest),
            consumed_tokens: 1,
            observed_memory_bytes: 16,
        })
    }
    fn unload(&mut self, _: mw::DriverModelHandle) -> Result<(), mw::Error> {
        Ok(())
    }
}

struct Validator {
    store: Rc<RefCell<Artifacts>>,
    config: GenerationExecutionConfigV1,
    observation: Digest32,
    reject: bool,
    calls: usize,
}
impl mw::GenerationOutputValidatorV1 for Validator {
    fn validate(
        &mut self,
        decision: &codex_hepta_ndu::GenerationExecutionDecisionV1,
        result: &mw::InferenceExecutionObservation,
    ) -> Result<mw::GenerationWorkerEvidenceV1, String> {
        self.calls += 1;
        if self.reject {
            return Err("fixed output rejection".into());
        }
        let digest = result
            .output_digest
            .as_deref()
            .ok_or("missing actual output")?;
        let store = self.store.borrow();
        let bytes = store.outputs.get(digest).ok_or("missing stored output")?;
        if *bytes != 5_i64.to_le_bytes() || Digest32::of_bytes(bytes).to_string() != digest {
            return Err("actual scalar output mismatch".into());
        }
        let interpretation = match decision.action {
            GenerationActionV1::Emit => mw::GenerationWorkerInterpretationV1::Completed,
            GenerationActionV1::Refine(0) => mw::GenerationWorkerInterpretationV1::Refined {
                next_state: 1,
                observation_digest: self.observation,
            },
            _ => return Err("fixture action".into()),
        };
        Ok(mw::GenerationWorkerEvidenceV1 {
            task_digest: self.config.task_digest,
            validator_digest: self.config.validator_digest,
            output_digest: Digest32::from_str(digest).map_err(|e| e.to_string())?,
            interpretation,
        })
    }
}

struct Generator {
    worker: mw::InferenceWorker<ScalarDriver>,
    session: mw::GenerationWorkerSessionV1,
    validator: Validator,
    store: Rc<RefCell<Artifacts>>,
    manifest: mw::ModelManifest,
}
fn generator(
    cell: &crate::GenerationCellObservationV1,
    status: mw::ExecutionStatus,
    refine: bool,
) -> issuer::Result<Generator> {
    let store = Rc::new(RefCell::new(Artifacts::default()));
    let digest = d("cell scalar fixture model").to_string();
    let manifest = mw::ModelManifest {
        model_id: "model".into(),
        model_digest: digest.clone(),
        weights_digest: digest.clone(),
        tokenizer_digest: digest.clone(),
        preprocessor_digest: digest.clone(),
        quantization_digest: digest.clone(),
        runtime_digest: digest.clone(),
        device_digest: digest,
        maximum_tokens: 16,
    };
    let mut worker = mw::InferenceWorker::new(
        1,
        "worker".into(),
        2,
        mw::ResourceGrant {
            grant_id: "grant".into(),
            authority_epoch: 1,
            generation: 2,
            expires_at_ms: 100,
            revoked: false,
            maximum_models: 1,
            maximum_active_requests: 1,
            maximum_memory_bytes: 128,
            semantic_digest: d("fixture grant").to_string(),
        },
        ScalarDriver {
            body: cell.input_bytes().to_vec(),
            store: Rc::clone(&store),
            status,
        },
    )?;
    worker.load_model(1, manifest.clone())?;
    let config = GenerationExecutionConfigV1 {
        session_id: 23,
        task_digest: d("actual scalar output five"),
        validator_digest: d("cell scalar validator"),
        initial_state: 0,
        initial_observation_digest: cell.observation_digest(),
    };
    let emission = GenerationCompletionStateV1 {
        emission: Some(GenerationEmissionV1 {
            utility: 0.9,
            cost_units: 1,
        }),
        refinements: vec![],
    };
    let states = if refine {
        vec![
            GenerationCompletionStateV1 {
                emission: None,
                refinements: vec![GenerationRefinementV1 {
                    cost_units: 1,
                    utility_charge: 0.0,
                    outcomes: vec![GenerationOutcomeV1 {
                        probability: 1.0,
                        next_state: 1,
                    }],
                }],
            },
            emission,
        ]
    } else {
        vec![emission]
    };
    let session = mw::GenerationWorkerSessionV1::new(
        &worker,
        "model",
        config,
        GenerationCompletionModelV1 {
            states,
            budget_units: 3,
            horizon: u16::from(refine),
            utility: GenerationUtilityV1::ExpectedValue,
        },
    )?;
    let validator = Validator {
        store: Rc::clone(&store),
        config,
        observation: cell.observation_digest(),
        reject: false,
        calls: 0,
    };
    Ok(Generator {
        worker,
        session,
        validator,
        store,
        manifest,
    })
}
fn request(
    g: &Generator,
    cell: &crate::GenerationCellObservationV1,
    id: &str,
) -> mw::WorkerRequest {
    let payload = cell.input_digest().to_string();
    mw::WorkerRequest {
        request_id: id.into(),
        reservation_id: format!("reservation-{id}"),
        model_digest: g.manifest.model_digest.clone(),
        payload_digest: payload.clone(),
        maximum_tokens: 16,
        deadline_ms: 50,
        lease_payload_digest: payload,
        reservation_model_digest: g.manifest.model_digest.clone(),
        reservation_maximum_tokens: 16,
        cancelled: false,
    }
}
