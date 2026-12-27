//! Fixed, opt-in saved numeric test. No Encoder or Cell dispatch occurs here.
use super::critic4::{
    CriticControlQ24V1, SequenceCritic4ProgressV1, SequenceCritic4RequestV1,
    SequenceCritic4WorkV1,
    evaluate_sequence_critic4_v1, evaluate_sequence_critic4_k256_v1,
};
use crate::LoadedSequenceHeadV1;
use crate::model_worker::SequenceReadFenceV3;
use codex_hepta_infer_core::sequence_feature_v3::{
    FeatureCoordinatesV3, FeatureModalityV3, FeatureSequenceIdentityV3,
    ImmutableFeatureSequenceV3,
};
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde::Deserialize;
use serde_json::{Value, json};
use std::collections::BTreeSet;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Seek};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::{SystemTime, UNIX_EPOCH};

const Q: i64 = 1 << 24;
const FIXTURE_CAP: u64 = 2 * 1024 * 1024;
const HEAD_CAP: u64 = 65536;
const RESULT_CAP: usize = 262144;
const ACTIONS: [&str; 4] = ["emit", "left", "right", "abstain"];
const SIDES: [&str; 2] = ["left", "right"];
type R<T> = Result<T, String>;
type Stamp = (u64, u64, u32, u32, u32, u64, u64, i64, i64, i64, i64);

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Identity {
    encoder_digest: String, tokenizer_digest: String, normalizer_digest: String,
    quantization_digest: String, preprocessing_digest: String,
    adapter_digest: String, preprocessor_digest: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Scope {
    principal_id: String, purpose_id: String, scope_id: String,
    generation: u64, authority_epoch: u64, expires_at_ms: u64,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Selection { slot: usize, side: usize, name: String, bytes: u64, sha256: String }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Control { weights_q24: [i64; 32], bias_q24: i64 }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Expected {
    projections_q24: [[i64; 2]; 4], scores_q32: [i64; 4],
    selected: usize, ties: Vec<usize>, interaction_q24: Option<i64>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    audit_key_id: usize, query_input_q24: Vec<i64>, legal: [bool; 4], expected: Expected,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Fixture {
    schema: String, identity: Identity, scope: Scope, heads: Vec<Selection>,
    control: Vec<Control>, rows: Vec<Row>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct HeadDocument {
    schema: String, cell_id: String, encoder_digest: String, tokenizer_digest: String,
    normalizer_digest: String, quantization_digest: String, preprocessing_digest: String,
    adapter_digest: String, modality: String, attention: String,
    query_q24: Vec<i64>, key_q24: Vec<i64>, value_q24: Vec<i64>,
    local_q24: Vec<i64>, bias_q24: i64,
}
#[derive(Default)]
struct Io {
    path_read_attempts: u64, path_read_returns: u64, verified_bytes: u64,
    loader_attempts: u64, loader_returns: u64, accepted_loader_bytes: u64,
}

fn need(ok: bool, rule: &str) -> R<()> {
    if ok { Ok(()) } else { Err(rule.to_owned()) }
}
fn stamp(m: &fs::Metadata) -> Stamp {
    (m.dev(), m.ino(), m.mode(), m.uid(), m.gid(), m.len(), m.nlink(),
     m.mtime(), m.mtime_nsec(), m.ctime(), m.ctime_nsec())
}
fn digest(text: &str) -> R<Digest32> {
    let value: Digest32 = text.parse::<Digest32>().map_err(|e| format!("{e:?}"))?;
    need(!value.is_zero() && value.to_string() == text, "canonical nonzero digest")?;
    Ok(value)
}
fn now_ms() -> R<u64> {
    u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)
        .map_err(|e| e.to_string())?.as_millis()).map_err(|e| e.to_string())
}
fn canonical_path(path: &Path) -> R<()> {
    need(path.is_absolute() && path.to_string_lossy().len() <= 4096,
         "bounded absolute path")?;
    need(fs::canonicalize(path).map_err(|e| e.to_string())?.as_path() == path,
         "canonical non-symlink path")
}
fn open_selected(
    path: &Path, cap: u64, bytes: Option<u64>, sha: Digest32, io: &mut Io,
) -> R<(File, Vec<u8>, Stamp)> {
    io.path_read_attempts += 1;
    canonical_path(path)?;
    let before = fs::symlink_metadata(path).map_err(|e| e.to_string())?;
    need(before.is_file() && before.nlink() == 1 && before.len() <= cap
         && bytes.is_none_or(|n| n == before.len()), "regular selected file and cap")?;
    let original = stamp(&before);
    let mut file = OpenOptions::new().read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK)
        .open(path).map_err(|e| e.to_string())?;
    need(stamp(&file.metadata().map_err(|e| e.to_string())?) == original,
         "opened full file identity")?;
    let mut raw = Vec::new();
    Read::by_ref(&mut file).take(cap + 1).read_to_end(&mut raw)
        .map_err(|e| e.to_string())?;
    need(raw.len() as u64 == before.len() && Digest32::of_bytes(&raw) == sha
         && stamp(&file.metadata().map_err(|e| e.to_string())?) == original
         && stamp(&fs::symlink_metadata(path).map_err(|e| e.to_string())?) == original,
         "whole selected bytes and metadata")?;
    io.path_read_returns += 1;
    io.verified_bytes += raw.len() as u64;
    file.rewind().map_err(|e| e.to_string())?;
    Ok((file, raw, original))
}
fn head_profile(raw: &[u8], selected: &Selection, id: &Identity) -> R<()> {
    let h: HeadDocument = serde_json::from_slice(raw).map_err(|e| e.to_string())?;
    need(h.schema == "hepta.sequence-reader.head.v1"
        && h.cell_id == format!("english-risk-fixed-{}-{}", ACTIONS[selected.slot], SIDES[selected.side])
        && h.modality == "text" && h.attention == "causal" && h.bias_q24 == 0
        && h.query_q24 == vec![0; 384] && h.key_q24 == vec![0; 384]
        && h.value_q24.len() == 384 && h.value_q24 == h.local_q24
        && h.value_q24.iter().all(|x| (-Q..=Q).contains(x)), "original fixed side-head profile")?;
    let square: i128 = h.value_q24.iter().map(|x| i128::from(*x) * i128::from(*x)).sum();
    let l1: i128 = h.value_q24.iter().map(|x| i128::from(*x).abs()).sum();
    need(square <= 2_097_120_i128.pow(2) && l1 <= i128::from(3 * Q), "original exact side C")?;
    need(h.encoder_digest == id.encoder_digest && h.tokenizer_digest == id.tokenizer_digest
        && h.normalizer_digest == id.normalizer_digest
        && h.quantization_digest == id.quantization_digest
        && h.preprocessing_digest == id.preprocessing_digest
        && h.adapter_digest == id.adapter_digest, "all six original head identities")
}
fn key_digest(row: &Row) -> Digest32 {
    let mut raw = b"hepta.critic4.saved-public-key.v1\0".to_vec();
    for value in &row.query_input_q24 { raw.extend_from_slice(&value.to_be_bytes()); }
    for flag in row.legal { raw.push(u8::from(flag)); }
    Digest32::of_bytes(&raw)
}
fn sequence(f: &Fixture, row: &Row, side: usize) -> R<Arc<ImmutableFeatureSequenceV3>> {
    let id = &f.identity;
    let scope = &f.scope;
    let public_key = key_digest(row);
    // Only the public800 words and mask enter this numeric source identity.
    // The full fixture SHA, including expected assertions, is retained separately.
    let source = Digest32::of_parts(&[
        b"hepta.critic4.saved-public-input-frontier.v1\0", public_key.as_array(),
    ]);
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: StableId::new(scope.principal_id.clone()).map_err(|e| format!("{e:?}"))?,
            purpose_id: StableId::new(scope.purpose_id.clone()).map_err(|e| format!("{e:?}"))?,
            scope_id: StableId::new(scope.scope_id.clone()).map_err(|e| format!("{e:?}"))?,
            generation: Generation::new(scope.generation).map_err(|e| format!("{e:?}"))?,
            authority_epoch: scope.authority_epoch,
            encoder_digest: digest(&id.encoder_digest)?, tokenizer_digest: digest(&id.tokenizer_digest)?,
            preprocessor_digest: digest(&id.preprocessor_digest)?, normalizer_digest: digest(&id.normalizer_digest)?,
            quantization_digest: digest(&id.quantization_digest)?,
            source_frontier_digest: source, input_digest: public_key,
        },
        modality: FeatureModalityV3::Text,
        preprocessing_digest: digest(&id.preprocessing_digest)?,
        adapter_digest: digest(&id.adapter_digest)?,
    };
    let values = row.query_input_q24[side * 384..(side + 1) * 384].to_vec();
    let value = ImmutableFeatureSequenceV3::build(
        identity, scope.expires_at_ms, 1, 384, Arc::from(values.into_boxed_slice()),
        Arc::from([1_u8]), Arc::from([FeatureCoordinatesV3::default()]),
    ).map_err(|e| format!("{e:?}"))?;
    Ok(Arc::new(value))
}
fn progress_json(p: &SequenceCritic4ProgressV1) -> Value {
    let sides: Vec<_> = p.side_batches.iter().map(|v| v.as_ref().map(|b| json!({
        "feature_identity_digest":b.feature_identity_digest.to_string(),
        "feature_content_digest":b.feature_content_digest.to_string(),
        "observation_digest":b.observation_digest.to_string(),
        "scores_q24":b.cells.iter().map(|c| c.score_q24).collect::<Vec<_>>(),
        "attention_pairs":b.attention_pairs,
    }))).collect();
    let mut value = json!({"stage":p.stage,"complete":p.complete,"sides":sides,"slots":p.slots,
        "work":{"kernel_attempts":p.work.kernel_attempts,"kernel_returns":p.work.kernel_returns,
            "head_returns":p.work.head_returns,"attention_pairs":p.work.attention_pairs,
            "control_multiplies":p.work.control_multiplies,"control_returns":p.work.control_returns}});
    if p.work.interaction_attempts != 0 {
        value["interaction"] = p.interaction.as_ref().map(|j| json!({
            "offsets_q24":j.offsets_q24,"numerator_decimal":j.numerator.to_string(),
            "rounded_product":j.rounded_product,"j_q24":j.j_q24})).unwrap_or(Value::Null);
        value["interaction_work"] = json!({"attempts":p.work.interaction_attempts,
            "offset_adds":p.work.interaction_offset_adds,"multiplies":p.work.interaction_multiplies,
            "rne_returns":p.work.interaction_rne_returns,"slot_adds":p.work.interaction_slot_adds});
    }
    value
}

fn run(record: &mut Value, io: &mut Io, k256: bool) -> R<()> {
    let prefix = if k256 { "HEPTA_CRITIC4_K256" } else { "HEPTA_CRITIC4" };
    let fixture_path = PathBuf::from(std::env::var(format!("{prefix}_FIXTURE")).map_err(|e| e.to_string())?);
    let fixture_sha = digest(&std::env::var(format!("{prefix}_FIXTURE_SHA256")).map_err(|e| e.to_string())?)?;
    let head_dir = PathBuf::from(std::env::var(format!("{prefix}_HEAD_DIRECTORY")).map_err(|e| e.to_string())?);
    canonical_path(&head_dir)?;
    need(fs::symlink_metadata(&head_dir).map_err(|e| e.to_string())?.is_dir(), "selected head directory")?;
    let (file, raw, fixture_stamp) = open_selected(&fixture_path, FIXTURE_CAP, None, fixture_sha, io)?;
    drop(file);
    record["fixture"] = json!({"bytes":raw.len(),"sha256":fixture_sha.to_string()});
    let f: Fixture = serde_json::from_slice(&raw).map_err(|e| e.to_string())?;
    let fixture_schema = if k256 { "hepta.sequence-reader.critic4-k256-native-fixture.v1" }
        else { "hepta.sequence-reader.critic4-native-fixture.v1" };
    need(f.schema == fixture_schema
         && f.heads.len() == 8 && f.control.len() == 4 && f.rows.len() == 88, "fixed8/4/88 fixture")?;
    need(f.scope.authority_epoch > 0 && f.scope.generation > 0
         && now_ms()? < f.scope.expires_at_ms, "current numeric source scope")?;
    for name in [&f.scope.principal_id, &f.scope.purpose_id, &f.scope.scope_id] {
        need(!name.is_empty() && name.len() <= 128, "bounded numeric scope ID")?;
    }
    let mut audit_ids = BTreeSet::new();
    let mut keys = BTreeSet::new();
    for row in &f.rows {
        need(row.audit_key_id < 240 && audit_ids.insert(row.audit_key_id)
             && row.query_input_q24.len() == 800
             && row.query_input_q24.iter().all(|x| (-Q..=Q).contains(x))
             && row.legal[0] && row.legal[3]
             && row.expected.interaction_q24.is_some() == k256,
             "all88 original complete public inputs and explicit arithmetic profile")?;
        need(keys.insert(key_digest(row).to_string()), "distinct complete800 plus legal4 keys")?;
    }
    let mut ordered: Vec<_> = f.heads.iter().collect();
    ordered.sort_by_key(|item| (item.slot, item.side));
    let mut loaded = Vec::new();
    let mut selected_stamps = Vec::new();
    let mut head_receipts = Vec::new();
    record["stage"] = json!("head_admission");
    for (i, selected) in ordered.iter().enumerate() {
        record["current_head_index"] = json!(i);
        need(selected.slot == i / 2 && selected.side == i % 2 && selected.bytes > 0
             && selected.name == format!("CRITIC_{}_{}_HEAD.json", ACTIONS[i/2], SIDES[i%2]),
             "fixed ordered8 artifact selections")?;
        let sha = digest(&selected.sha256)?;
        let path = head_dir.join(&selected.name);
        let (file, bytes, before) = open_selected(&path, HEAD_CAP, Some(selected.bytes), sha, io)?;
        head_profile(&bytes, selected, &f.identity)?;
        let handle = file.try_clone().map_err(|e| e.to_string())?;
        io.loader_attempts += 1;
        let head = LoadedSequenceHeadV1::load(handle, sha).map_err(|e| e.to_string())?;
        io.loader_returns += 1;
        io.accepted_loader_bytes += selected.bytes;
        need(stamp(&file.metadata().map_err(|e| e.to_string())?) == before
             && stamp(&fs::symlink_metadata(&path).map_err(|e| e.to_string())?) == before,
             "original loader preserved exact selected file")?;
        drop(file);
        head_receipts.push(json!({"slot":selected.slot,"side":selected.side,"bytes":selected.bytes,
            "artifact_sha256":head.artifact_digest().to_string(),"head_digest":head.head().digest().to_string()}));
        selected_stamps.push(before);
        loaded.push(head);
        record["loaded_heads"] = json!(head_receipts);
    }
    let mut it = loaded.into_iter();
    let mut pairs = Vec::new();
    for _ in 0..4 {
        pairs.push([it.next().ok_or("missing left head")?, it.next().ok_or("missing right head")?]);
    }
    let heads: [[LoadedSequenceHeadV1; 2]; 4] = pairs.try_into().map_err(|_| "head array shape")?;
    let control = CriticControlQ24V1 {
        weights_q24: std::array::from_fn(|a| f.control[a].weights_q24),
        bias_q24: std::array::from_fn(|a| f.control[a].bias_q24),
    };
    let mut matching = 0;
    let mut total = SequenceCritic4WorkV1::default();
    record["stage"] = json!("native_readout");
    for row in &f.rows {
        record["current_audit_key_id"] = json!(row.audit_key_id);
        let left = sequence(&f, row, 0)?;
        let right = sequence(&f, row, 1)?;
        let now = now_ms()?;
        let make_fence = |s: &Arc<ImmutableFeatureSequenceV3>| SequenceReadFenceV3 {
            now_ms:now, expected_identity:s.identity().clone(),
            expected_content_digest:s.content_digest(), maximum_attention_pairs:4,
        };
        let left_fence = make_fence(&left);
        let right_fence = make_fence(&right);
        let words: [i64; 32] = row.query_input_q24[768..800].try_into().map_err(|_| "control shape")?;
        let mut p = SequenceCritic4ProgressV1::default();
        // No expected value, audit ID or desired slot enters this request.
        let request = SequenceCritic4RequestV1 {
            left:&left,right:&right,left_fence:&left_fence,right_fence:&right_fence,
            heads:&heads,control:&control,control_words_q24:&words,legal:row.legal,
        };
        let result = if k256 { evaluate_sequence_critic4_k256_v1(request, &mut p) }
            else { evaluate_sequence_critic4_v1(request, &mut p) };
        total.kernel_attempts += p.work.kernel_attempts;
        total.kernel_returns += p.work.kernel_returns;
        total.head_returns += p.work.head_returns;
        total.attention_pairs += p.work.attention_pairs;
        total.control_multiplies += p.work.control_multiplies;
        total.control_returns += p.work.control_returns;
        total.interaction_attempts += p.work.interaction_attempts;
        total.interaction_offset_adds += p.work.interaction_offset_adds;
        total.interaction_multiplies += p.work.interaction_multiplies;
        total.interaction_rne_returns += p.work.interaction_rne_returns;
        total.interaction_slot_adds += p.work.interaction_slot_adds;
        record["work"] = json!({"kernel_attempts":total.kernel_attempts,
            "kernel_returns":total.kernel_returns,"head_returns":total.head_returns,
            "attention_pairs":total.attention_pairs,"control_multiplies":total.control_multiplies,
            "control_returns":total.control_returns});
        if k256 {
            record["interaction_work"] = json!({"attempts":total.interaction_attempts,
                "offset_adds":total.interaction_offset_adds,"multiplies":total.interaction_multiplies,
                "rne_returns":total.interaction_rne_returns,"slot_adds":total.interaction_slot_adds});
        }
        let mut item = json!({"audit_key_id":row.audit_key_id,"input_digest":key_digest(row).to_string(),
            "progress":progress_json(&p),"matches":null});
        if let Ok(actual) = &result {
            let same = actual.projections_q24 == row.expected.projections_q24
                && actual.scores_q32 == row.expected.scores_q32
                && actual.selected == row.expected.selected && actual.ties == row.expected.ties
                && actual.interaction_q24 == row.expected.interaction_q24;
            matching += usize::from(same);
            record["matching_rows"] = json!(matching);
            item["actual"] = json!({"projections_q24":actual.projections_q24,
                "control_q24":actual.control_q24,"mixed_q24":actual.mixed_q24,
                "clipped_q24":actual.clipped_q24,"scores_q32":actual.scores_q32,
                "selected":actual.selected,"ties":actual.ties});
            if k256 { item["actual"]["interaction_q24"] = json!(actual.interaction_q24); }
            item["matches"] = json!(same);
        }
        record["rows"].as_array_mut().ok_or("record rows")?.push(item);
        result.map_err(|e| e.to_string())?;
    }
    record["matching_rows"] = json!(matching);
    record["readout_complete"] = json!(true);
    record["stage"] = json!("input_readback");
    for (i, selected) in ordered.iter().enumerate() {
        let (file, _, after) = open_selected(&head_dir.join(&selected.name), HEAD_CAP,
            Some(selected.bytes), digest(&selected.sha256)?, io)?;
        drop(file);
        need(after == selected_stamps[i], "whole HEAD first/last metadata")?;
    }
    let (file, last, after) = open_selected(&fixture_path, FIXTURE_CAP,
        Some(raw.len() as u64), fixture_sha, io)?;
    drop(file);
    need(after == fixture_stamp && last == raw, "whole fixture first/last identity")?;
    record["inputs_unchanged"] = json!(true);
    need(matching == 88 && io.loader_attempts == 8 && io.loader_returns == 8,
         "all8 original loads and88 exact readouts")?;
    need(total.kernel_attempts == 176 && total.kernel_returns == 176
         && total.head_returns == 704 && total.attention_pairs == 704
         && total.control_multiplies == 11264 && total.control_returns == 352,
         "original kernel and control work observed at all88 keys")?;
    let n = if k256 { 88 } else { 0 };
    need(total.interaction_attempts == n && total.interaction_offset_adds == 2*n
         && total.interaction_multiplies == 2*n && total.interaction_rne_returns == n
         && total.interaction_slot_adds == 2*n, "fixed interaction work matches explicit profile")?;
    record["summary"] = json!({"kernel_calls":total.kernel_returns,"head_returns":total.head_returns,
        "attention_pairs":total.attention_pairs,
        "logical_projection_multiply_terms":total.head_returns * 1536,
        "control_multiplies":total.control_multiplies,
        "control_returns":total.control_returns,"score_words":total.control_returns,
        "matching_rows":matching});
    record["stage"] = json!("complete");
    Ok(())
}

fn run_profile(k256: bool) -> R<()> {
    let schema = if k256 { "hepta.sequence-reader.critic4-k256-native-check.v1" }
        else { "hepta.sequence-reader.critic4-native-check.v1" };
    let marker = if k256 { "HEPTA_CRITIC4_K256_NATIVE" } else { "HEPTA_CRITIC4_NATIVE" };
    let mut record = json!({"schema":schema,
        "stage":"admission","rows":[],"loaded_heads":[],"matching_rows":0,
        "readout_complete":false,"inputs_unchanged":false,"passed":false,"first_error":null,
        "encoder_calls":0,"fits":0,"Cell_dispatches":0,"NDU_effect_grants":0,
        "saved_nominal_inputs":true,"critic_value_calibration_claimed":false});
    let mut io = Io::default();
    let result = run(&mut record, &mut io, k256);
    record["passed"] = json!(result.is_ok());
    if let Err(error) = &result {
        record["first_error"] = json!(error.chars().take(2048).collect::<String>());
    }
    record["io"] = json!({"path_read_attempts":io.path_read_attempts,
        "path_read_returns":io.path_read_returns,"verified_bytes":io.verified_bytes,
        "loader_attempts":io.loader_attempts,"loader_returns":io.loader_returns,
        "accepted_loader_bytes":io.accepted_loader_bytes,"writes":0});
    let raw = serde_json::to_string(&record).map_err(|e| e.to_string())?;
    if raw.len() > RESULT_CAP {
        println!("{marker} {}", json!({"passed":false,"first_error":"bounded result cap",
            "readout_complete":record["readout_complete"],"retained_rows":record["rows"].as_array().map(Vec::len)}));
        return Err("bounded result cap; full result not emitted".to_owned());
    }
    println!("{marker} {raw}");
    result
}

#[test]
#[ignore = "requires exact selected8 original HEAD files and a Root-bound saved88 fixture"]
fn accepted_eight_heads_and_88_keys_match_original_reader() -> R<()> {
    run_profile(false)
}

#[test]
#[ignore = "requires separately accepted K256 HEADs and original Python88 interaction evidence"]
fn accepted_k256_eight_heads_and_88_keys_match_original_reader() -> R<()> {
    run_profile(true)
}
