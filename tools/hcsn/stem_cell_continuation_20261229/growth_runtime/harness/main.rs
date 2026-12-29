mod driver;
mod support;
use codex_hepta_neuron::{
    AnchorWitnessStore, CellHeadV1, FileAnchorWitnessStore, JournalAnchor, JournalScope,
    SharedEncoderOwnerV1, SharedEncoderRequestV1, canonical_shared_encoder_input_digest_v1,
};
use driver::HiaDriver;
use std::fs::{self, OpenOptions};
use std::io::Read;
use std::path::{Path, PathBuf};
use support::*;

fn anchor_json(anchor: Option<JournalAnchor>) -> Value {
    match anchor {
        Some(a) => {
            json!({"sequence":a.sequence,"checkpoint_digest":a.checkpoint_digest.to_string()})
        }
        None => Value::Null,
    }
}
fn parse_anchor(value: &Value) -> Result<Option<JournalAnchor>> {
    if value.is_null() {
        return Ok(None);
    }
    Ok(Some(JournalAnchor {
        sequence: number(value, "sequence")?,
        checkpoint_digest: digest(text(value, "checkpoint_digest")?)?,
    }))
}
fn checkpoint(store: &Path, anchor: JournalAnchor, binding: &Value, scope: &str) -> Result<Value> {
    let path = store
        .join("checkpoints")
        .join(format!("{}.json", anchor.checkpoint_digest));
    require(
        sha(&path)? == anchor.checkpoint_digest,
        "checkpoint digest mismatch",
    )?;
    let prior = read_json(path)?;
    require(
        prior["scope"] == scope
            && prior["runtime_model_id"] == binding["runtime_model_id"]
            && prior["feature_schema_id"] == binding["feature_schema_id"]
            && prior["encoder_digest"] == binding["encoder_digest"]
            && prior["encoder_generation"] == binding["encoder_generation"]
            && prior["sequence"] == anchor.sequence,
        "checkpoint binding mismatch",
    )?;
    let state = store
        .join("states")
        .join(format!("{}.json", text(&prior, "state_file_sha256")?));
    require(
        sha(&state)?.to_string() == text(&prior, "state_file_sha256")?,
        "state byte digest mismatch",
    )?;
    Ok(prior)
}

fn run(root: &Path, job: &Value) -> Result<Value> {
    let binding_digest = sha(&root.join("BINDINGS.json"))?;
    require(
        binding_digest.to_string() == text(job, "bindings_sha256")?,
        "retained bindings mismatch",
    )?;
    let bindings = read_json(root.join("BINDINGS.json"))?;
    let stage = number(job, "stage")? as usize;
    let binding = bindings["models"].get(stage).ok_or("unknown model stage")?;
    require(
        number(binding, "stage")? as usize == stage,
        "stage ordering mismatch",
    )?;
    let scope = format!("scope:growth:{}", text(job, "partition")?);
    let generation = Generation::new(number(binding, "encoder_generation")?)?;
    let encoder_digest = digest(text(binding, "encoder_digest")?)?;
    let export_path = root.join(text(binding, "heads_path")?);
    require(
        sha(&export_path)?.to_string() == text(binding, "heads_sha256")?,
        "head export changed",
    )?;
    let export = read_json(export_path)?;
    require(
        export["feature_schema_id"] == binding["feature_schema_id"]
            && export["runtime_model_id"] == binding["runtime_model_id"],
        "head schema/model mismatch",
    )?;
    let heads = export["heads"]
        .as_array()
        .ok_or("missing heads")?
        .iter()
        .map(|head| {
            CellHeadV1::new(
                id(text(head, "cell_id")?)?,
                Generation::new(number(head, "generation")?)?,
                digest(text(head, "encoder_digest")?)?,
                digest(text(head, "head_digest")?)?,
                number(head, "input_width")? as usize,
                number(head, "action_width")? as usize,
                integers(&head["weights_q24"])?,
                integers(&head["bias_q24"])?,
                head["abstain_threshold_q24"]
                    .as_i64()
                    .ok_or("missing threshold")?,
            )
            .map_err(Into::into)
        })
        .collect::<Result<Vec<_>>>()?;
    require(heads.len() == 11, "eleven heads required")?;
    let store = root.join("store");
    for name in ["witnesses", "states", "checkpoints", "work"] {
        fs::create_dir_all(store.join(name))?;
    }
    let partition = Digest32::of_bytes(scope.as_bytes());
    let witness_path = store
        .join("witnesses")
        .join(format!("{stage}-{partition}.witness"));
    let mut journal_scope = JournalScope {
        scope_digest: partition,
        objective_digest: digest(text(&bindings, "objective_digest")?)?,
    };
    if job["negative"] == "witness-scope" {
        journal_scope.scope_digest = Digest32::of_bytes(b"different-scope");
    }
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(witness_path)?;
    let mut witness = FileAnchorWitnessStore::open(file, journal_scope, generation, 64)?;
    let current = witness.current()?;
    require(
        current == parse_anchor(&job["expected_anchor"])?,
        "retained anchor does not match witness",
    )?;
    let sequence = current.map_or(1, |a| a.sequence + 1);
    let prior = if let Some(anchor) = current {
        checkpoint(&store, anchor, binding, &scope)?
    } else {
        Value::Null
    };
    let mut migration = Value::Null;
    if !job["migration"].is_null() {
        require(current.is_none(), "migration target already exists")?;
        let source_stage = number(&job["migration"], "source_stage")? as usize;
        require(
            source_stage + 1 == stage,
            "migration must use immediate predecessor",
        )?;
        let source_binding = &bindings["models"][source_stage];
        let source_anchor =
            parse_anchor(&job["migration"]["anchor"])?.ok_or("migration source anchor missing")?;
        let source_path = store
            .join("witnesses")
            .join(format!("{source_stage}-{partition}.witness"));
        let source_file = OpenOptions::new()
            .read(true)
            .write(true)
            .open(source_path)?;
        let source_witness = FileAnchorWitnessStore::open(
            source_file,
            journal_scope,
            Generation::new(number(source_binding, "encoder_generation")?)?,
            64,
        )?;
        require(
            source_witness.current()? == Some(source_anchor),
            "migration retained source is not current",
        )?;
        let source = checkpoint(&store, source_anchor, source_binding, &scope)?;
        migration = json!({"source_stage":source_stage,"anchor":anchor_json(Some(source_anchor)),
            "state_path":store.join("states").join(format!("{}.json",text(&source,"state_file_sha256")?)),
            "state_content_digest":source["state_content_digest"]});
    }
    let frame = &job["frame"];
    let raw = serde_json::to_vec(frame)?;
    let inputs: Vec<i64> = raw.iter().map(|v| i64::from(*v) * 65536).collect();
    let mut request = SharedEncoderRequestV1 {
        request_id: id(&format!("request:{stage}:{partition}:{sequence}"))?,
        generation,
        encoder_digest,
        input_digest: canonical_shared_encoder_input_digest_v1(&inputs),
        input_features_q24: inputs,
    };
    if job["negative"] == "generation" {
        request.generation = Generation::new(generation.get() + 1)?;
    }
    if job["negative"] == "encoder" {
        request.encoder_digest = Digest32::of_bytes(b"wrong-encoder");
    }
    if job["negative"] == "input-digest" {
        request.input_digest = Digest32::of_bytes(b"wrong-input");
    }
    let token = Digest32::of_bytes(&serde_json::to_vec(job)?).to_string();
    let work = store.join("work").join(&token);
    fs::create_dir_all(&work)?;
    let state_path = if prior.is_null() {
        Value::Null
    } else {
        json!(
            store
                .join("states")
                .join(format!("{}.json", text(&prior, "state_file_sha256")?))
        )
    };
    let pending = work.join("next-state.json");
    let worker_request = json!({"root":root,"stage":stage,"scope":scope,"bindings_sha256":binding_digest.to_string(),
        "encoder_digest":encoder_digest.to_string(),"python":text(job,"python")?,"state_path":state_path,
        "state_content_digest":prior["state_content_digest"],"migration":migration,
        "output_state_path":pending,"log_dir":work.join("hia")});
    let driver = HiaDriver {
        worker_path: PathBuf::from(text(&bindings, "worker_path")?),
        request: worker_request,
        calls: 0,
        result: None,
        error: None,
    };
    let mut encoder = SharedEncoderOwnerV1::new(encoder_digest, generation, driver)?;
    let ids = heads
        .iter()
        .map(|head| head.cell_id().clone())
        .collect::<Vec<_>>();
    let batch_result = encoder.encode_for_cells(&request, &ids);
    let driver = encoder.into_driver();
    let batch = match batch_result {
        Ok(batch) => batch,
        Err(error) => {
            return Ok(
                json!({"ok":false,"error":error.to_string(),"driver_calls":driver.calls,
            "driver_error":driver.error,"worker":driver.result}),
            );
        }
    };
    let worker = driver.result.ok_or("worker missing")?;
    require(
        driver.calls == 1,
        "shared driver must run once for all eleven cells",
    )?;
    require(
        worker["frame"] == *frame,
        "raw Event+Metadata changed in transport",
    )?;
    let mut evaluated = Vec::new();
    for (index, head) in heads.iter().enumerate() {
        let output = head.evaluate(&batch)?;
        require(
            json!(output.action_logits_q24.as_ref()) == worker["heads_q24"][index],
            "CellHead differs from HIA full-width output",
        )?;
        require(
            json!(output.value_q24) == worker["heads_q24"][3][0]
                && json!(output.uncertainty_q24) == worker["features_q24"][4],
            "CellHead auxiliary output mismatch",
        )?;
        evaluated.push(json!({"cell_id":output.cell_id.as_str(),"head_digest":output.head_digest.to_string(),
            "action_digest":output.action_digest.to_string(),"action_logits_q24":output.action_logits_q24.as_ref(),
            "value_q24":output.value_q24,"uncertainty_q24":output.uncertainty_q24,"abstain":output.abstain}));
    }
    let state_bytes = fs::read(&pending)?;
    let state_sha = Digest32::of_bytes(&state_bytes);
    require(
        state_sha.to_string() == text(&worker, "state_file_sha256")?,
        "worker state changed",
    )?;
    persist(
        &store.join("states").join(format!("{state_sha}.json")),
        &state_bytes,
    )?;
    let next_checkpoint = json!({"schema":"hepta.hcsn.growth-runtime.checkpoint.v1","scope":scope,
        "runtime_model_id":binding["runtime_model_id"],"feature_schema_id":binding["feature_schema_id"],
        "encoder_digest":encoder_digest.to_string(),"encoder_generation":generation.get(),"sequence":sequence,
        "previous_anchor":anchor_json(current),"migration_source":migration,"state_file_sha256":state_sha.to_string(),
        "state_content_digest":worker["state_content_digest"],"input_digest":request.input_digest.to_string(),
        "feature_digest":batch.feature_digest().to_string(),"export_sha256":binding["heads_sha256"]});
    let checkpoint_bytes = serde_json::to_vec(&next_checkpoint)?;
    let next = JournalAnchor {
        sequence,
        checkpoint_digest: Digest32::of_bytes(&checkpoint_bytes),
    };
    persist(
        &store
            .join("checkpoints")
            .join(format!("{}.json", next.checkpoint_digest)),
        &checkpoint_bytes,
    )?;
    witness.compare_and_swap(current, next)?;
    require(witness.current()? == Some(next), "witness ACK mismatch")?;
    Ok(
        json!({"ok":true,"pid":std::process::id(),"stage":stage,"partition":job["partition"],
        "anchor":anchor_json(Some(next)),"previous_anchor":anchor_json(current),"checkpoint":next_checkpoint,
        "worker":worker,"driver_calls":driver.calls,"heads":evaluated,"input_digest":request.input_digest.to_string(),
        "feature_digest":batch.feature_digest().to_string(),"grants_authority":false,
        "production_shared_encoder_owner_used":true,"production_cell_heads_used":11,
        "production_file_anchor_witness_used":true,"production_cell_owner_journal_used":false}),
    )
}

fn main() {
    let result = (|| -> Result<Value> {
        let root = std::env::args().nth(1).ok_or("missing runtime root")?;
        let mut bytes = String::new();
        std::io::stdin().read_to_string(&mut bytes)?;
        run(&fs::canonicalize(root)?, &serde_json::from_str(&bytes)?)
    })();
    match result {
        Ok(value) => println!("{value}"),
        Err(error) => println!(
            "{}",
            json!({"ok":false,"error":error.to_string(),"grants_authority":false})
        ),
    }
}
