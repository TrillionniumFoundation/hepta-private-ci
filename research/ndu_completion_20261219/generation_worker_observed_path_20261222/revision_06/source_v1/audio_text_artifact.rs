//! The frozen report is parsed as data. No tokenizer/model or decoder is loaded.
use std::fs::{File, OpenOptions};
use std::io::Read;
use std::path::Path;
use std::time::Instant;
use serde::Deserialize;
use codex_hepta_types::Digest32;
use super::{AudioTextValidationIoV1, Binding, AUDIO_TEXT_MEDIA_TYPE_V1, need};

pub(super) const REPORT_CAP: usize = 2 * 1024 * 1024;
pub(super) const SHARDS: [(&str, u64, &str); 4] = [
    ("model-00001-of-00004.safetensors", 4992396112, "8b35dfdb5e496fd487d09b57b993bfd42726f8883d8b248c72a9c3e4aa623089"),
    ("model-00002-of-00004.safetensors", 4991481280, "87ad192520ebda1eb404f566dea689c95d2e3aa52ea7d1bef508419f2a829e18"),
    ("model-00003-of-00004.safetensors", 4828352366, "cf26b729c709cfe7d4937b9f8361c079708e8a1bfe8ffa71e85e34e814382b49"),
    ("model-00004-of-00004.safetensors", 1263460480, "c1110575f31d68d39ddd890f3935971a2c76d8add5e112b2aad9098d34090d43"),
];
#[derive(Deserialize)]
struct Shard { name: String, bytes: u64, sha256: String }
#[derive(Deserialize)]
struct Gate { all_shards_verified: bool, tensor_keys: u32, audio_keys: u32,
    original_shard_bytes: u64, shards: Vec<Shard> }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Payload { media_type: String, encoding: String, bytes: usize, sha256: String,
    semantic_accuracy_evaluated: bool, full_physical_mac: Option<u64> }
#[derive(Deserialize)]
struct Input { wav_sha256: String, pcm_sha256: String, source_rate: u32, model_rate: u32,
    original_pcm_frame_range: Vec<u32>, input_ids: Vec<u32>, prompt: String,
    context_tokens: u64, feature_shape: Vec<u64>, feature_lengths: Vec<u64>,
    audio_indices: Vec<Vec<Vec<u64>>>,
    pcm_decode_attempts: u32, resample_attempts: u32, frontend_attempts: u32 }
#[derive(Deserialize)]
struct Counts { frontend: u32, audio_encoder: u32, audio_projection: u32, lm_head: usize }
#[derive(Deserialize)]
struct Core { kind: String, index: usize, completed: bool, output_shape: Option<Vec<u64>> }
#[derive(Deserialize)]
struct Body { index: usize, shape: Vec<u64>, linear_begin: usize, linear_end: usize, completed: bool }
#[derive(Deserialize)]
struct Layer { kind: String, input_shape: Vec<u64>, output_shape: Vec<u64>, completed: bool,
    macs: u64, in_channels: Option<u64>, out_channels: Option<u64>,
    groups: Option<u64>, kernel_size: Option<Vec<u64>> }
#[derive(Deserialize)]
struct Resources {
    #[serde(rename = "VmRSS_bytes")] rss: u64,
    #[serde(rename = "VmHWM_bytes")] hwm: u64,
    ru_maxrss_process_bytes: u64, cuda_allocated: u64, cuda_reserved: u64,
    cuda_peak_allocated: u64, cuda_peak_reserved: u64,
}
#[derive(Deserialize)]
struct Report {
    schema: String, passed: bool, model_revision: String, seed: u64, max_new_tokens: u32,
    requested_denoising_steps: u32, actual_generate_attempts: u32, actual_optimizer_updates: u32,
    actual_backward_calls: u32, audio_input_is_continuous_sensevoice: bool,
    audio_output_decoder_called: bool, image_or_video_output_claimed: bool,
    linear_and_conv_macs_exclude_attention_norm_resample_fbank_softmax_and_quantization: bool,
    non_mac_model_and_preprocessing_operations_in_request_wall: bool,
    request_wall_excludes_final_evidence_write: bool,
    owner_binding: Binding, owner_checkpoint: Gate, owner_text_payload: Payload,
    input_preparation: Input, canvas: Vec<u32>, generated_token_ids: Vec<u32>,
    generated_token_strings: Vec<String>, decoded_text: String, history: Vec<Vec<u32>>,
    remaining_masks: u32, nontext_media_positions: Vec<usize>,
    linear_calls: Vec<Layer>, conv1d_calls: Vec<Layer>, core_calls: Vec<Core>,
    backbone_calls: Vec<Body>, call_counts: Counts, completed_linear_macs: u64,
    completed_conv1d_macs: u64, incomplete_operator_calls: u32,
    cleanup_errors: Vec<serde_json::Value>, resources_before: Resources, resources_after: Resources,
    request_wall_ns: u64, request_cpu_ns: u64, payload_completion_is_not_asr_accuracy: bool,
    owner_binding_wall_ns: u64, owner_binding_cpu_ns: u64,
    owner_payload_projection_wall_ns: u64, owner_payload_projection_cpu_ns: u64,
    #[serde(default)] error_type: Option<String>,
    #[serde(default)] cleanup_traceback: Option<String>,
    #[serde(default)] owner_payload_error: Option<serde_json::Value>,
}
pub(super) struct Checked {
    pub text_sha256: Digest32, pub text_bytes: usize, pub body_calls: usize,
    pub linear_macs: u64, pub conv_macs: u64, pub wall_ns: u64, pub cpu_ns: u64,
    pub binding_wall_ns: u64, pub binding_cpu_ns: u64, pub payload_wall_ns: u64, pub payload_cpu_ns: u64,
}

fn product(values: &[u64]) -> Result<u64, String> {
    values.iter().try_fold(1_u64, |x, y| x.checked_mul(*y).ok_or("shape product overflow".into()))
}
fn layer_macs(rows: &[Layer], kind: &str) -> Result<u64, String> {
    let mut total = 0_u64;
    for row in rows {
        need(row.kind == kind && row.completed && !row.input_shape.is_empty()
            && row.input_shape.len() <= 4 && !row.output_shape.is_empty()
            && row.output_shape.len() <= 4 && row.input_shape.iter().chain(&row.output_shape)
            .all(|x| (1..=176264).contains(x)), "complete bounded layer")?;
        let macs = if kind == "linear" {
            need(row.input_shape.len() == row.output_shape.len()
                && row.input_shape[..row.input_shape.len()-1]
                    == row.output_shape[..row.output_shape.len()-1], "linear shape")?;
            product(&row.input_shape)?.checked_mul(*row.output_shape.last().ok_or("linear output")?)
                .ok_or("linear MAC overflow")?
        } else {
            let input = row.in_channels.ok_or("missing observed conv input channels")?;
            let output = row.out_channels.ok_or("missing observed conv output channels")?;
            let groups = row.groups.ok_or("missing observed conv groups")?;
            let kernel = row.kernel_size.as_ref().ok_or("missing observed conv kernel")?;
            need(row.input_shape.len() == 3 && row.output_shape.len() == 3
                && row.input_shape[0] == row.output_shape[0]
                && row.input_shape[1] == input && row.output_shape[1] == output
                && groups > 0 && input % groups == 0 && output % groups == 0 && kernel.len() == 1
                && (1..=176264).contains(&kernel[0]), "observed conv shape")?;
            product(&row.output_shape)?.checked_mul(input / groups)
                .and_then(|x| x.checked_mul(kernel[0])).ok_or("conv MAC overflow")?
        };
        need(macs == row.macs && macs > 0 && macs < 10_000_000_000_000, "observed layer MAC")?;
        total = total.checked_add(macs).ok_or("MAC sum overflow")?;
    }
    Ok(total)
}
fn resource_bound(r: &Resources) -> Result<(), String> {
    need([r.rss, r.hwm, r.ru_maxrss_process_bytes].iter().all(|x| *x <= 8_u64 << 30)
        && r.cuda_peak_reserved <= 13_u64 << 30 && r.cuda_allocated <= r.cuda_peak_allocated
        && r.cuda_reserved <= r.cuda_peak_reserved, "original resource observations")
}
fn is_media(s: &str) -> bool {
    matches!(s, "<|audio|>" | "<|image|>" | "<|video|>" | "<|begin_of_audio|>"
        | "<|end_of_audio|>" | "<|context_of_audio|>" | "<|begin_of_image|>"
        | "<|end_of_image|>" | "<|context_of_image|>" | "<|begin_of_video|>"
        | "<|end_of_video|>" | "<|context_of_video|>")
        || ["<|audio_", "<|image_", "<|video_"].iter().any(|p| s.starts_with(p))
}
pub(super) fn check(raw: &[u8], binding: &Binding) -> Result<Checked, String> {
    need(!raw.is_empty() && raw.len() <= REPORT_CAP, "report byte cap")?;
    let r: Report = serde_json::from_slice(raw).map_err(|e| e.to_string())?;
    need(r.schema == "hepta.omni.real-audio-text-request.v1" && r.passed
        && r.model_revision == "2233ee1ae2aa2b63e00466197afdeea0ca9e0901"
        && r.seed == 20261220 && r.max_new_tokens == 32 && r.requested_denoising_steps == 8
        && r.actual_generate_attempts == 1 && r.actual_optimizer_updates == 0 && r.actual_backward_calls == 0
        && r.audio_input_is_continuous_sensevoice && !r.audio_output_decoder_called
        && !r.image_or_video_output_claimed && r.owner_binding == *binding
        && r.error_type.is_none() && r.cleanup_traceback.is_none() && r.owner_payload_error.is_none()
        && r.cleanup_errors.is_empty() && r.incomplete_operator_calls == 0, "complete frozen producer")?;
    let g = &r.owner_checkpoint;
    need(g.all_shards_verified && g.tensor_keys == 1260 && g.audio_keys == 921
        && g.original_shard_bytes == 16075690238 && g.shards.len() == 4
        && g.shards.iter().zip(SHARDS).all(|(x,(n,b,h))|
            x.name == n && x.bytes == b && x.sha256 == h), "original complete checkpoint gate")?;
    let input = &r.input_preparation;
    need(input.wav_sha256 == "504c3f2eeb5d25fc7a846aefd7f33b093d3aaf4a5f8dbcd01ee75bd8fe44860f"
        && input.pcm_sha256 == "ac8fa95aa43cd70d947a7f7acdf729e85b5074abb8b88800ff35574b3d47eeea"
        && input.source_rate == 24000 && input.model_rate == 16000
        && input.original_pcm_frame_range == [0,24000]
        && input.pcm_decode_attempts == 1 && input.resample_attempts == 1 && input.frontend_attempts == 1
        && !input.input_ids.is_empty() && input.input_ids.len() <= 128
        && input.input_ids.iter().all(|x| *x < 176264 && *x != 151666), "fixed actual audio input")?;
    need(Digest32::of_bytes(input.prompt.as_bytes()).to_string()
            == "a784c194b059b1262f971a69fcddc9795cdd6d4dc042d5afaa7aa442a4e0724d"
        && input.feature_shape.len() == 2 && (1..=32).contains(&input.feature_shape[0])
        && input.feature_shape[1] == 560
        && input.context_tokens == input.feature_shape[0]+4
        && input.feature_lengths == [input.feature_shape[0]]
        && input.audio_indices.len() == 2
        && input.audio_indices.iter().all(|x| x.len() == 1
            && x[0].len() == input.context_tokens as usize)
        && input.audio_indices[0][0].iter().all(|x| *x == 0),
        "actual continuous audio feature and index extent")?;
    let positions = &input.audio_indices[1][0];
    need(positions[0] > 0 && positions.last().is_some_and(|x| x.checked_add(1).is_some_and(|v| v < input.input_ids.len() as u64))
        && positions.windows(2).all(|x| x[0].checked_add(1) == Some(x[1])),
        "actual contiguous audio positions")?;
    need(r.generated_token_ids.len() == 32 && r.generated_token_strings.len() == 32
        && r.generated_token_ids.iter().all(|x| *x < 176264 && *x != 151666)
        && r.remaining_masks == 0 && r.nontext_media_positions.is_empty()
        && r.generated_token_strings.iter().all(|s| !is_media(s))
        && r.canvas.len() == input.input_ids.len()+32
        && r.canvas.iter().all(|x| *x < 176264)
        && r.canvas[r.canvas.len()-32..] == r.generated_token_ids, "actual complete text tokens")?;
    let n = r.backbone_calls.len();
    need((1..=8).contains(&n) && r.history.len() == n
        && r.history.iter().all(|h| h.len() == r.canvas.len() && h.iter().all(|x| *x < 176264))
        && r.call_counts.frontend == 1 && r.call_counts.audio_encoder == 1
        && r.call_counts.audio_projection == 1 && r.call_counts.lm_head == n
        && r.core_calls.len() == n+3 && r.linear_calls.len() == 282+197*n
        && r.conv1d_calls.len() == 70, "complete actual call inventory")?;
    // The fixed generate(None, inputs_embeds=...) sampler uses zero token
    // placeholders for the prompt. Real prompt/audio content is in embeddings.
    need(r.canvas[..input.input_ids.len()].iter().all(|x| *x == 0)
        && r.history.iter().all(|h| h[..input.input_ids.len()].iter().all(|x| *x == 0)),
        "original embedding-only sampler zero prefix")?;
    // Official histories.append(x.clone()) runs after each update/default hook.
    need(r.history.last() == Some(&r.canvas), "last post-update history equals final canvas")?;
    for (i,b) in r.backbone_calls.iter().enumerate() {
        need(b.completed && b.index == i && b.shape == [1,r.canvas.len() as u64,3584]
            && b.linear_end <= r.linear_calls.len()
            && b.linear_begin.checked_add(197) == Some(b.linear_end)
            && b.linear_begin == 282 + 197*i && b.linear_end == 282 + 197*(i+1),
            "complete continuous frontend-to-backbone linear coverage")?;
    }
    for (kind,count) in [("frontend",1),("audio_encoder",1),("audio_projection",1),("lm_head",n)] {
        let rows: Vec<_> = r.core_calls.iter().filter(|x| x.kind == kind).collect();
        need(rows.len() == count && rows.iter().enumerate().all(|(i,x)| x.index == i && x.completed),
             "complete actual core rows")?;
        if kind == "audio_encoder" || kind == "audio_projection" {
            let width = if kind == "audio_encoder" { 512 } else { 3584 };
            need(rows[0].output_shape.as_deref() == Some(&[1,input.context_tokens,width][..]),
                 "actual continuous encoder/projection output")?;
        }
    }
    let linear = layer_macs(&r.linear_calls, "linear")?;
    let conv = layer_macs(&r.conv1d_calls, "conv1d")?;
    need(linear == r.completed_linear_macs && conv == r.completed_conv1d_macs
        && r.linear_and_conv_macs_exclude_attention_norm_resample_fbank_softmax_and_quantization
        && r.non_mac_model_and_preprocessing_operations_in_request_wall
        && r.request_wall_excludes_final_evidence_write && r.payload_completion_is_not_asr_accuracy,
        "honest partial work and completion scope")?;
    resource_bound(&r.resources_before)?; resource_bound(&r.resources_after)?;
    let text = r.decoded_text.as_bytes();
    let payload = &r.owner_text_payload;
    let text_sha = Digest32::of_bytes(text);
    need(!r.decoded_text.trim().is_empty() && text.len() <= 16384
        && payload.media_type == AUDIO_TEXT_MEDIA_TYPE_V1 && payload.encoding == "utf-8"
        && payload.bytes == text.len() && payload.sha256 == text_sha.to_string()
        && !payload.semantic_accuracy_evaluated && payload.full_physical_mac.is_none()
        && r.request_wall_ns > 0 && r.request_cpu_ns > 0, "actual decoded text identity")?;
    Ok(Checked { text_sha256: text_sha, text_bytes: text.len(), body_calls: n,
        linear_macs: linear, conv_macs: conv, wall_ns: r.request_wall_ns, cpu_ns: r.request_cpu_ns,
        binding_wall_ns: r.owner_binding_wall_ns, binding_cpu_ns: r.owner_binding_cpu_ns,
        payload_wall_ns: r.owner_payload_projection_wall_ns, payload_cpu_ns: r.owner_payload_projection_cpu_ns })
}

#[cfg(unix)]
pub(super) fn read_report(path: &Path, io: &mut AudioTextValidationIoV1) -> Result<Vec<u8>, String> {
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    let started = Instant::now();
    let mut file: File = OpenOptions::new().read(true).custom_flags(libc::O_NOFOLLOW)
        .open(path).map_err(|e| e.to_string())?;
    let before = file.metadata().map_err(|e| e.to_string())?;
    need(before.is_file() && before.nlink() == 1 && before.len() <= REPORT_CAP as u64,
        "single regular bounded report")?;
    let stamp = |m: &std::fs::Metadata| (m.dev(),m.ino(),m.mode(),m.uid(),m.gid(),
        m.nlink(),m.len(),m.mtime(),m.mtime_nsec(),m.ctime(),m.ctime_nsec());
    let mut raw = Vec::with_capacity(before.len() as usize);
    let mut block = [0_u8; 32768];
    let mut eof = false;
    for _ in 0..132 {
        need(started.elapsed().as_secs_f64() <= 5.0, "artifact read deadline")?;
        let limit = (REPORT_CAP+1-raw.len()).min(block.len());
        io.read_calls_attempted += 1;
        match file.read(&mut block[..limit]) {
            Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e.to_string()),
            Ok(0) => { eof = true; break; }
            Ok(n) => { io.read_bytes_returned += n as u64; raw.extend_from_slice(&block[..n]); need(raw.len() <= REPORT_CAP, "artifact byte cap")?; }
        }
    }
    let after = file.metadata().map_err(|e| e.to_string())?;
    let named = std::fs::symlink_metadata(path).map_err(|e| e.to_string())?;
    need(eof && raw.len() as u64 == before.len() && stamp(&before) == stamp(&after)
        && stamp(&before) == stamp(&named) && started.elapsed().as_secs_f64() <= 5.0,
        "complete stable artifact read")?;
    Ok(raw)
}
#[cfg(not(unix))]
pub(super) fn read_report(_path: &Path, _io: &mut AudioTextValidationIoV1) -> Result<Vec<u8>, String> {
    Err("audio artifact reader requires the admitted Unix host".into())
}
