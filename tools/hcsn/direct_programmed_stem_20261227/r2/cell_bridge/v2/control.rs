//! Local execution and readback of one admitted canonical Cell request.
//! Receipt construction records actual execution; it grants no worker authority.

use crate::heap_peak_since;
use crate::heap_window;
use crate::process_driver::ProcessSharedEncoderDriver;
use crate::resident_bytes;
use crate::Q;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::json;
use serde_json::Value;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

type AnyError = Box<dyn std::error::Error>;

pub fn head(
    cell: StableId,
    generation: Generation,
    encoder: Digest32,
) -> Result<(CellHeadV1, Digest32), AnyError> {
    let mut weights = vec![0; 5 * 9];
    for (row, column) in [8, 3, 4].into_iter().enumerate() {
        weights[row * 9 + column] = 4 * Q;
    }
    weights[3 * 9 + 5] = 4 * Q;
    weights[4 * 9] = -Q;
    let bias = vec![0, 0, 0, 0, Q];
    let digest =
        canonical_cell_head_digest_v1(&cell, generation, encoder, 9, 3, &weights, &bias, Q);
    Ok((
        CellHeadV1::new(cell, generation, encoder, digest, 9, 3, weights, bias, Q)?,
        digest,
    ))
}

fn tuple(runtime: &NeuronRuntimeConfigV1) -> NeuronModelRuntimeTupleV1 {
    NeuronModelRuntimeTupleV1 {
        model_id: runtime.model_id.clone(),
        model_manifest_digest: runtime.model_manifest_digest,
        weights_digest: runtime.weights_digest,
        tokenizer_digest: runtime.tokenizer_digest,
        preprocessor_digest: runtime.preprocessor_digest,
        quantization_digest: runtime.quantization_digest,
        runtime_digest: runtime.runtime_digest,
        device_digest: runtime.device_digest,
    }
}

fn number(v: &Value, key: &str) -> Result<u64, AnyError> {
    v[key]
        .as_u64()
        .ok_or_else(|| format!("invalid measured {key}").into())
}

fn vector(v: &Value, key: &str) -> Result<Vec<i64>, AnyError> {
    v[key]
        .as_array()
        .ok_or("missing observed vector")?
        .iter()
        .map(|x| {
            x.as_i64()
                .ok_or_else(|| "noninteger observed vector".into())
        })
        .collect()
}

fn observation(
    record: &Value,
    runtime: &NeuronRuntimeConfigV1,
) -> Result<NeuronFeatureObservationV1, AnyError> {
    let o = &record["observation"];
    Ok(NeuronFeatureObservationV1 {
        encoder_digest: runtime.encoder_digest,
        head_digest: runtime.head_digest,
        drive_q24: vector(o, "drive_q24")?,
        prediction_q24: vector(o, "prediction_q24")?,
        observed_memory_bytes: number(o, "observed_memory_bytes")?,
        transient_allocation_bytes: number(o, "transient_allocation_bytes")?,
        latency_micros: number(o, "latency_micros")?,
        queue_age_micros: 0,
        status: NeuronFeatureTerminalStatusV1::Succeeded,
    })
}

fn read_record(path: &Path) -> Result<Value, AnyError> {
    let bytes = fs::read(path)?;
    if bytes.len() > 64 * 1024 {
        return Err("record too large".into());
    }
    let mut record: Value = serde_json::from_slice(&bytes)?;
    let digest = record
        .as_object_mut()
        .ok_or("record object")?
        .remove("record_digest")
        .ok_or("missing record digest")?;
    if digest.as_str()
        != Some(
            Digest32::of_bytes(&serde_json::to_vec(&record)?)
                .to_string()
                .as_str(),
        )
    {
        return Err("corrupt execution record".into());
    }
    Ok(record)
}

fn persist_record(path: &Path, mut record: Value) -> Result<(), AnyError> {
    let digest = Digest32::of_bytes(&serde_json::to_vec(&record)?);
    record["record_digest"] = json!(digest.to_string());
    let bytes = serde_json::to_vec(&record)?;
    if bytes.len() > 64 * 1024 {
        return Err("record too large".into());
    }
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(&bytes)?;
    file.sync_all()?;
    File::open(path.parent().ok_or("record parent")?)?.sync_all()?;
    Ok(())
}

pub struct Control {
    pub runtime: NeuronRuntimeConfigV1,
    pub cell: StableId,
    pub provider_scope: String,
    pub argv: Vec<String>,
    pub cwd: PathBuf,
    pub expected_revision: u64,
    pub record_dir: PathBuf,
    pub fail_after_record: bool,
    pub queue_times: Arc<Mutex<Vec<u64>>>,
    pub calls: u64,
    pub last_record: Option<PathBuf>,
    pub diagnostic: Option<String>,
}

impl Control {
    fn execute(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, AnyError> {
        if request.generation != self.runtime.generation
            || request.model_id != self.runtime.model_id
            || request.encoder_digest != self.runtime.encoder_digest
            || request.head_digest != self.runtime.head_digest
            || request.weights_digest != self.runtime.weights_digest
            || request.expected_output_width != 5
            || request.feature_vector_q24.len() != 6
        {
            return Err("unbound local control request".into());
        }
        let request_digest = neuron_feature_request_digest_v1(request)?;
        let (admitted_at, dispatch_at) = {
            let times = self
                .queue_times
                .lock()
                .map_err(|_| "clock observation poisoned")?;
            if times.len() != 2 {
                return Err("original admission/dispatch samples missing".into());
            }
            (times[0], times[1])
        };
        let queue_age = dispatch_at
            .checked_sub(admitted_at)
            .ok_or("clock reversal")?;
        let record_path = self.record_dir.join(format!("{request_digest}.json"));
        if record_path.exists() {
            return Err("record already exists: readback required".into());
        }
        let heap_start = heap_window();
        let start = Instant::now();
        let driver = ProcessSharedEncoderDriver {
            argv: self.argv.clone(),
            cwd: self.cwd.clone(),
            provider_scope: self.provider_scope.clone(),
            generation: self.runtime.generation,
            encoder_digest: self.runtime.encoder_digest,
            expected_revision: self.expected_revision,
            timeout: Duration::from_secs(30),
            attempted_calls: 0,
            successful_calls: 0,
            indeterminate: false,
            receipts: Vec::new(),
        };
        let mut shared = SharedEncoderOwnerV1::new(
            self.runtime.encoder_digest,
            self.runtime.generation,
            driver,
        )?;
        let bridge = SharedEncoderRequestV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&request.feature_vector_q24),
            input_features_q24: request.feature_vector_q24.clone(),
        };
        self.calls += 1;
        let batch = shared.encode_for_cells(&bridge, &[self.cell.clone()])?;
        let (head, digest) = head(
            self.cell.clone(),
            request.generation,
            request.encoder_digest,
        )?;
        if digest != request.head_digest {
            return Err("head digest differs".into());
        }
        let output = head.evaluate(&batch)?;
        let mut drive = output.action_logits_q24.to_vec();
        drive.extend_from_slice(&[0, 0]);
        // Explicit zero-reference predictor for this integration profile. These
        // five coordinates are action utilities, not readiness probabilities.
        let prediction = vec![0; 5];
        let driver = shared.into_driver();
        if driver.attempted_calls != 1 || driver.successful_calls != 1 {
            return Err("dispatch count".into());
        }
        let invocation = driver.receipts.last().ok_or("missing invocation")?;
        let mut response = invocation["response"].clone();
        let measurement = response
            .as_object_mut()
            .ok_or("response object")?
            .remove("_measurement")
            .ok_or("missing measured provider cost")?;
        if measurement["schema"] != "hcsn.local-provider-observation.v1"
            || measurement["native_allocation_coverage_complete"] != false
        {
            return Err("unsupported measurement semantics".into());
        }
        let provider_rss = number(&measurement, "observed_memory_bytes")?;
        let python_heap = number(&measurement, "python_traced_heap_peak_bytes")?;
        let latency = u64::try_from(start.elapsed().as_micros())?.max(1);
        if provider_rss == 0 || python_heap == 0 || number(&measurement, "latency_micros")? == 0 {
            return Err("missing actual resource observations".into());
        }
        let native_heap = heap_peak_since(heap_start);
        let observed_memory = resident_bytes()?
            .checked_add(provider_rss)
            .ok_or("RSS overflow")?;
        let transient = native_heap
            .checked_add(python_heap)
            .ok_or("heap overflow")?;
        let o = NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            drive_q24: drive.clone(),
            prediction_q24: prediction.clone(),
            observed_memory_bytes: observed_memory,
            transient_allocation_bytes: transient,
            queue_age_micros: 0,
            latency_micros: latency,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let receipt = build_neuron_feature_receipt_v1(request, tuple(&self.runtime), o)?;
        let record = json!({"schema":"hcsn.cell-control.execution.v2",
            "request_digest":request_digest.to_string(),"provider_scope":self.provider_scope,
            "admitted_at_micros":admitted_at,"dispatch_at_micros":dispatch_at,"host_queue_age_micros":queue_age,
            "bridge_request":invocation["request"],"bridge_response":response,
            "measurement":measurement,"native_tracked_heap_peak_bytes":native_heap,
            "observation":{"drive_q24":drive,"prediction_q24":prediction,
                "observed_memory_bytes":observed_memory,"transient_allocation_bytes":transient,
                "latency_micros":latency},
            "receipt_digest":receipt.receipt_digest.to_string(),
            "runtime_tuple_digest":receipt.runtime_tuple_digest.to_string()});
        persist_record(&record_path, record)?;
        self.last_record = Some(record_path);
        self.expected_revision = driver.expected_revision;
        if self.fail_after_record {
            // Exit inside the control call, before CellOwner records queue cost.
            // The exact original clock samples survive in this durable receipt.
            println!(
                "{}",
                serde_json::to_string(&json!({"status":"crashed-after-model-record",
                "physical_calls":self.calls,"model_record":self.last_record,
                "host_queue_age_micros":queue_age,"owner_queue_cost_recorded":false}))?
            );
            std::io::stdout().flush()?;
            std::process::exit(73);
        }
        Ok(receipt)
    }
}

impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.execute(request).map_err(|e| {
            self.diagnostic = Some(e.to_string());
            NeuronModelError::Indeterminate
        })
    }
}

/// The host invokes the provider's mode=ro original-result lookup beforehand.
/// This port only reads the resulting observation and the original durable
/// execution receipt. It cannot spawn, reserve, execute, or rebuild a model.
pub struct Readback {
    pub runtime: NeuronRuntimeConfigV1,
    pub provider_scope: String,
    pub record_dir: PathBuf,
    pub original_lookup: PathBuf,
    pub reads: u64,
    pub queue_evidence: Option<(u64, u64)>,
    pub diagnostic: Option<String>,
}

impl Readback {
    pub fn recorded_queue(
        &mut self,
        request: &NeuronFeatureRequestV1,
        admitted_at: u64,
    ) -> Result<Option<u64>, AnyError> {
        self.queue_evidence = None;
        if self.read(request)?.is_none() {
            return Ok(None);
        }
        let (original_admission, age) = self
            .queue_evidence
            .take()
            .ok_or("missing original queue evidence")?;
        if original_admission != admitted_at {
            return Err("original admission clock differs".into());
        }
        Ok(Some(age))
    }

    fn read(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, AnyError> {
        self.reads += 1;
        let request_digest = neuron_feature_request_digest_v1(request)?;
        let path = self.record_dir.join(format!("{request_digest}.json"));
        if !path.is_file() {
            return Ok(None);
        }
        let record = read_record(&path)?;
        if record["schema"] != "hcsn.cell-control.execution.v2"
            || record["request_digest"] != request_digest.to_string()
            || record["provider_scope"] != self.provider_scope
        {
            return Err("execution record request binding".into());
        }
        let raw = fs::read(&self.original_lookup)?;
        if raw.len() > 64 * 1024 {
            return Err("readback observation too large".into());
        }
        let lookup: Value = serde_json::from_slice(&raw)?;
        if lookup["requested"] != record["bridge_request"] || lookup["result"]["executed"] != false
        {
            return Err("lookup is not the read-only original request".into());
        }
        if lookup["result"]["found"] == false {
            return Ok(None);
        }
        if lookup["result"]["found"] != true
            || lookup["result"]["original_response"] != record["bridge_response"]
        {
            return Err("provider readback differs from executed result".into());
        }
        let receipt = build_neuron_feature_receipt_v1(
            request,
            tuple(&self.runtime),
            observation(&record, &self.runtime)?,
        )?;
        let admitted_at = number(&record, "admitted_at_micros")?;
        let dispatch_at = number(&record, "dispatch_at_micros")?;
        let age = number(&record, "host_queue_age_micros")?;
        if dispatch_at.checked_sub(admitted_at) != Some(age) {
            return Err("recorded queue samples differ".into());
        }
        self.queue_evidence = Some((admitted_at, age));
        if record["receipt_digest"] != receipt.receipt_digest.to_string()
            || record["runtime_tuple_digest"] != receipt.runtime_tuple_digest.to_string()
        {
            return Err("receipt identity changed during readback".into());
        }
        Ok(Some(receipt))
    }
}

impl CellInferenceReadbackPortV1 for Readback {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.read(request).map_err(|e| {
            self.diagnostic = Some(e.to_string());
            NeuronModelError::Rejected
        })
    }
}
