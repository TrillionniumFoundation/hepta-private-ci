//! Original retained results; this file does not invoke a library or an oracle.
use super::Result;
use super::checked;
use super::files;
use super::owner_setup::Owner;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::fs;
use std::path::Path;
use std::path::PathBuf;

pub fn scope(s: &CellScopeV1) -> Value {
    json!({"agent":s.agent_id.as_str(),"cell":s.cell_id.as_str(),"run":s.run_id.as_str(),
        "principal":s.principal_digest.to_string(),"digest":s.digest().to_string()})
}
pub fn window(w: CellMemCreditWindowV1) -> Value {
    json!({"epoch":w.clock_epoch().to_string(),"not_before":w.not_before_micros(),
        "deadline":w.deadline_micros()})
}
pub fn snapshot(s: &CellMemSnapshotV1) -> Result<Value> {
    let r = checked(s.checkpoint.registers())?;
    Ok(
        json!({"scope":scope(&s.scope),"definition":s.definition_digest.to_string(),
        "source_frontier":s.source_frontier.to_string(),"writer_epoch":s.writer_epoch,
        "revision":s.revision,"checkpoint":s.checkpoint.encode().to_vec(),
        "checkpoint_sha256":s.checkpoint.digest().to_string(),
        "macro_sequence":s.checkpoint.macro_sequence(),
        "registers":r.map(|x|json!({"generation":x.generation,"epoch":x.memory_epoch,
            "revision":x.revision,"sequence":x.request_sequence,
            "present":x.present,"value_q24":x.value_q24}))}),
    )
}
pub fn receipt(r: &CellMemReceiptV1) -> Result<Value> {
    Ok(json!({"operation_id":r.operation_id.as_str(),
        "operation_digest":r.operation_digest.to_string(),
        "before":snapshot(&r.before)?,"after":snapshot(&r.after)?,
        "native_calls":r.native_calls,"dispatch_wall_nanos":r.dispatch_wall_nanos}))
}
pub fn usage(owner: &Owner) -> Result<Value> {
    let u = checked(owner.usage())?;
    Ok(json!({"native_lower":u.native_call_lower_bound(),
        "native_upper":u.native_call_upper_bound(),
        "unresolved_upper":u.unresolved_call_upper_bound(),
        "returned_transport_wall_nanos":u.returned_transport_wall_nanos().to_string(),
        "credit_journal_bytes":u.journal_bytes(),"material_bytes":u.material_bytes(),
        "pending":checked(owner.has_pending())?}))
}
macro_rules! raw {
    ($r:expr) => {{
        let r=$r;
        json!({"status":r.status,"input_before":r.input_before,
            "input_after":r.input_after,"output_before":r.output_before,
            "output_after":r.output_after,"workspace_before":r.workspace_before,
            "workspace_after":r.workspace_after})
    }}
}
pub fn trace(r: &CellVersionTraceReceiptV1) -> Value {
    json!({"library":r.request().library_digest().to_string(),
        "input":r.request().input().to_vec(),
        "context":r.request().context().to_string(),
        "command_source":r.request().command_source().to_string(),
        "state_after":r.state_after().as_bytes().to_vec(),
        "state_digest":r.state_after().state_digest().to_string(),
        "credits_q24":r.credits_q24(),"raw":raw!(r.native_return())})
}
pub fn origin(root: &Path, o: &CellMemWriteOriginV1) -> Result<()> {
    files::create_dir(root)?;
    let p = o.parameters();
    files::save(&root.join("HEAD.raw"), p.head_bytes())?;
    files::save(&root.join("SOURCE_MATERIAL.raw"), p.source_material())?;
    let f = o.forward();
    files::save_json(
        &root.join("ORIGIN.json"),
        &json!({
        "identity":o.identity().to_string(),"value_q24":o.value_q24(),
        "parameters":{"identity":p.identity().to_string(),"scope":scope(p.parameter_scope()),
            "definition":p.definition_digest().to_string(),
            "compatibility":p.compatibility_digest().to_string(),
            "bundle":p.bundle_digest().to_string(),
            "head_sha256":p.head_content_digest().to_string(),
            "source_sha256":Digest32::of_bytes(p.source_material()).to_string(),
            "bias_q24":p.bias_q24()},
        "window":window(o.window()),"input_digest":o.input().digest().to_string(),
        "input_before":snapshot(&o.input().snapshot)?,
        "macro_sequence":o.input().macro_sequence,
        "forward":{"library":f.request().library_digest().to_string(),
            "context":f.request().context().to_string(),"input":f.request().input().to_vec(),
            "theta_q24":f.request().theta_q24(),"value_q24":f.value_q24(),
            "raw":raw!(f.native_return())},
        "birth":trace(o.birth()),"advance":trace(o.advance())}),
    )
}
pub fn write_result(root: &Path, r: &CellMemCreditWriteReceiptV1) -> Result<()> {
    files::create_dir(root)?;
    origin(&root.join("origin"), r.origin())?;
    files::save(&root.join("MEM_ENVELOPE.raw"), r.material().as_bytes())?;
    files::save_json(
        &root.join("WRITE.json"),
        &json!({
        "origin":r.origin().identity().to_string(),"receipt":receipt(r.receipt())?,
        "observed_at":r.observed_at_micros(),"completion":format!("{:?}",r.completion()),
        "material_sha256":Digest32::of_bytes(r.material().as_bytes()).to_string()}),
    )
}
pub fn read_result(root: &Path, r: &CellMemReadUseV1) -> Result<()> {
    files::create_dir(root)?;
    files::save(&root.join("MEM_ENVELOPE.raw"), r.material().as_bytes())?;
    let q = r.request();
    files::save_json(
        &root.join("READ.json"),
        &json!({
        "use_id":r.use_id().as_str(),"origin":r.origin().identity().to_string(),
        "parameter_identity":r.origin().parameters().identity().to_string(),
        "slot":q.slot(),"consumer":q.consumer_digest().to_string(),
        "context":q.context_digest().to_string(),"loss":q.loss_id().as_str(),
        "outcome_source":q.outcome_source().to_string(),
        "operation":q.operation().operation_id().as_str(),
        "macro_sequence":q.operation().macro_sequence(),
        "window":window(q.operation().window()),"value_q24":r.value_q24(),
        "observed_at":r.observed_at_micros(),"completion":format!("{:?}",r.completion()),
        "material_sha256":Digest32::of_bytes(r.material().as_bytes()).to_string(),
        "receipt":receipt(r.receipt())?}),
    )
}
pub fn candidate(root: &Path, c: &CellMemCreditCandidateV1) -> Result<()> {
    files::create_dir(root)?;
    files::save(&root.join("CANDIDATE_HEAD.raw"), c.candidate_head_bytes())?;
    files::save_json(
        &root.join("CREDIT.json"),
        &json!({
        "parent":c.parameters().identity().to_string(),"head":c.parameters().head_content_digest().to_string(),
        "use_id":c.outcome().use_id().as_str(),"loss_id":c.outcome().loss_id().as_str(),
        "outcome_source":c.outcome().source_digest().to_string(),
        "target_q24":c.outcome().target_q24(),
        "outcome_observed_at":c.outcome().observed_at_micros(),
        "settlement_observed_at":c.observed_at_micros(),"window":window(c.settlement_window()),
        "completion":format!("{:?}",c.completion()),"credit_q24":c.credit_q24(),
        "cumulative":c.cumulative_credit_q24().to_string(),
        "accepted_cumulative":c.accepted_cumulative_credit_q24().to_string(),
        "consumption_key":c.consumption_key().to_string(),
        "consumed":c.consumed_keys().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "accepted":c.accepted_keys().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "expired":c.expired_keys().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "abandoned":c.abandoned_at_capture_count(),"trace":trace(c.trace_receipt()),
        "candidate_sha256":Digest32::of_bytes(c.candidate_head_bytes()).to_string(),
        "authority":format!("{:?}",c.authority()),
        "candidate_is_not_adopted":true}),
    )
}
#[derive(Eq, PartialEq)]
pub struct Tree(pub Vec<(PathBuf, Vec<u8>)>);
pub fn tree(root: &Path) -> Result<Tree> {
    let mut pending = vec![PathBuf::new()];
    let mut found = Vec::new();
    let mut total = 0_usize;
    while let Some(relative) = pending.pop() {
        if relative.components().count() > 4 {
            return Err("bounded owner tree depth".into());
        }
        let mut entries =
            fs::read_dir(root.join(&relative))?.collect::<std::io::Result<Vec<_>>>()?;
        entries.sort_by_key(std::fs::DirEntry::file_name);
        for entry in entries {
            let path = relative.join(entry.file_name());
            let meta = entry.file_type()?;
            if meta.is_dir() {
                pending.push(path);
                continue;
            }
            if !meta.is_file() {
                return Err("owner tree link/special file".into());
            }
            let raw = files::read_bounded(&root.join(&path), 2 * 1024 * 1024)?;
            total = total
                .checked_add(raw.len())
                .ok_or("owner tree bytes overflow")?;
            if total > 6 * 1024 * 1024 || found.len() >= 512 {
                return Err("bounded retained owner tree".into());
            }
            found.push((path, raw));
        }
    }
    found.sort_by(|a, b| a.0.cmp(&b.0));
    Ok(Tree(found))
}
pub fn tree_identity(tree: &Tree) -> Value {
    json!(
        tree.0
            .iter()
            .map(|(path, raw)| json!({
                "path":path,"bytes":raw.len(),"sha256":Digest32::of_bytes(raw).to_string()
            }))
            .collect::<Vec<_>>()
    )
}
pub fn save_tree(root: &Path, tree: &Tree) -> Result<()> {
    files::create_dir(root)?;
    for (relative, raw) in &tree.0 {
        if let Some(parent) = relative.parent() {
            let mut prefix = root.to_owned();
            for component in parent.components() {
                prefix.push(component);
                if !prefix.try_exists()? {
                    files::create_dir(&prefix)?;
                }
            }
        }
        files::save(&root.join(relative), raw)?;
    }
    files::save_json(&root.join("TREE_MANIFEST.json"), &tree_identity(tree))
}
