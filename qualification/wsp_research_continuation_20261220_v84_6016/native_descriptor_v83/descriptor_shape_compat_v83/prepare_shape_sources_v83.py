"""Create only the isolated descriptor-shape compatibility proposal.

This rewrites no old source, binary, configuration, journal or native request.
No test, build, model operation or runtime process is executed here.
"""
from pathlib import Path
import difflib, hashlib, json

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent

def sha(raw): return hashlib.sha256(raw).hexdigest()
def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as handle: handle.write(raw)
def enc(value): return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
def once(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)

old = (PRIOR / 'candidate/weight_tensor_cohort3072_v1.rs').read_text()
fixed = once(old, '    let tensor = &report["result"]["tensor"];', '''    let tensor = &report["result"]["tensor"];
    // The admitted descriptor uses canonical decimal strings so dimensions
    // remain exact above JavaScript's integer range. Match that versioned
    // representation exactly; do not coerce numbers or parse loose strings.
    let descriptor_shape: Vec<String> = expected_shape.iter().map(u64::to_string).collect();''')
fixed = once(fixed, 'tensor["shape"] != serde_json::to_value(expected_shape)?',
    'tensor["shape"] != serde_json::to_value(descriptor_shape)?')

old_tests = (PRIOR / 'candidate/weight_artifact_cohort3072_v1_tests.rs').read_text()
tests = once(old_tests, '"name":"A","dtype":"F32","shape":shape,',
    '"name":"A","dtype":"F32","shape":shape.iter().map(u64::to_string).collect::<Vec<_>>(),')
tests += r'''

// Real descriptor-to-admission integration. Under cfg(test), the unchanged
// inspect_tensor_descriptor runs the actual parser and its header/extent/probe
// checks in-process. Production worker-process dispatch is a later lifecycle
// qualification; no trained checkpoint or native parameter handler is used.
struct DescriptorFixture {
    path: std::path::PathBuf,
    bytes: Vec<u8>,
    source_sha256: String,
}
impl DescriptorFixture {
    fn assert_unchanged(&self) {
        assert_eq!(std::fs::read(&self.path).unwrap(), self.bytes);
    }
}
impl Drop for DescriptorFixture {
    fn drop(&mut self) { let _ = std::fs::remove_file(&self.path); }
}

async fn real_f32_descriptor() -> (DescriptorFixture, Value) {
    use std::io::{Seek, Write};
    let mut header = serde_json::to_vec(&json!({
        "A":{"dtype":"F32","shape":[4,768],"data_offsets":[0,12288]}
    })).unwrap();
    while header.len() % 8 != 0 { header.push(b' '); }
    let mut bytes = (header.len() as u64).to_le_bytes().to_vec();
    bytes.extend_from_slice(&header);
    bytes.resize(bytes.len() + 12288, 0);
    let source_sha256 = hex(&Sha256::digest(&bytes));
    let unique = format!("hepta-cohort3072-descriptor-{}-{}.safetensors",
        std::process::id(), std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos());
    let path = std::env::temp_dir().join(unique);
    let mut options = std::fs::OpenOptions::new();
    options.read(true).write(true).create_new(true);
    #[cfg(unix)] {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(&path).unwrap();
    file.write_all(&bytes).unwrap();
    file.sync_all().unwrap();
    file.rewind().unwrap();
    let fixture = DescriptorFixture { path, bytes, source_sha256 };
    let mut admitted = tokio::fs::File::from_std(file);
    let report = crate::mcp::rea_model::inspect_tensor_descriptor(&mut admitted, "A")
        .await.unwrap();
    drop(admitted);
    fixture.assert_unchanged();
    (fixture, report)
}

#[tokio::test]
async fn cohort3072_descriptor_real_full_3072() {
    let (fixture, report) = real_f32_descriptor().await;
    assert_eq!(report["result"]["tensor"]["shape"], json!(["4", "768"]));
    assert_eq!(report["result"]["tensor"]["storage_length_verified"], true);
    let m = member("A", 3072, vec![4, 768]);
    let patch = weight_tensor::cohort3072_v1::prepare(&fixture.source_sha256,
        &m.tensor_name, &m.expected_shape, &m.edits, &report).unwrap();
    assert_eq!(patch.changes.len(), 3072);
    assert_eq!(patch.tensor_byte_length, 12288);
    let start = report["result"]["tensor"]["file_offset"].as_u64().unwrap();
    assert_eq!(patch.changes[0].file_offset, start);
    assert_eq!(patch.changes[3071].file_offset, start + 3071 * 4);
    assert_eq!(patch.source_size_bytes, fixture.bytes.len() as u64);
    fixture.assert_unchanged();
}

#[tokio::test]
async fn cohort3072_descriptor_dimension_order_and_rank() {
    let (fixture, report) = real_f32_descriptor().await;
    // Equal element counts cannot substitute for the exact declared shape.
    for shape in [vec![3, 1024], vec![768, 4], vec![3072], vec![4, 768, 1]] {
        let m = member("A", 3072, shape);
        assert!(weight_tensor::cohort3072_v1::prepare(&fixture.source_sha256,
            &m.tensor_name, &m.expected_shape, &m.edits, &report).is_err());
    }
    fixture.assert_unchanged();
}

#[tokio::test]
async fn cohort3072_descriptor_requires_canonical_decimal_strings() {
    let (fixture, report) = real_f32_descriptor().await;
    let m = member("A", 3072, vec![4, 768]);
    for shape in [json!([4,768]), json!([4.0,768]), json!(["4",768]),
        json!(["04","768"]), json!(["+4","768"]), json!(["4 ","768"]),
        json!(["4","0768"]), json!(["4","768.0"]), json!(["4","7.68e2"]),
        json!(["４","768"]), json!(["4","18446744073709551616"]),
        json!([null,"768"]), json!([]), Value::Null, json!({"0":"4","1":"768"})]
    {
        let mut malformed = report.clone();
        malformed["result"]["tensor"]["shape"] = shape;
        assert!(weight_tensor::cohort3072_v1::prepare(&fixture.source_sha256,
            &m.tensor_name, &m.expected_shape, &m.edits, &malformed).is_err());
    }
    fixture.assert_unchanged();
}

#[tokio::test]
async fn cohort3072_descriptor_preserves_new_and_legacy_caps() {
    let (fixture, report) = real_f32_descriptor().await;
    let legacy = |count| PatchTensorParams {
        path: fixture.path.to_string_lossy().into_owned(),
        expected_sha256: fixture.source_sha256.clone(), tensor_name:"A".into(),
        edits: member("A", count, vec![4,768]).edits,
    };
    assert_eq!(weight_tensor::prepare(&legacy(1024), &report).unwrap().changes.len(), 1024);
    assert!(weight_tensor::prepare(&legacy(1025), &report).is_err());
    let m = member("A", 3073, vec![4,768]);
    assert!(weight_tensor::cohort3072_v1::prepare(&fixture.source_sha256,
        &m.tensor_name, &m.expected_shape, &m.edits, &report).is_err());
    fixture.assert_unchanged();
}
'''

files = []
for name, original, proposed in [
    ('weight_tensor_cohort3072_v1.rs', old, fixed),
    ('weight_artifact_cohort3072_v1_tests.rs', old_tests, tests),
]:
    raw = proposed.encode(); save(ROOT / 'candidate' / name, raw)
    delta = ''.join(difflib.unified_diff(original.splitlines(True), proposed.splitlines(True),
        fromfile='v81/'+name, tofile='v83/'+name)).encode()
    save(ROOT / (name+'.diff'), delta)
    files.append({'path':'candidate/'+name,'bytes':len(raw),'sha256':sha(raw),
        'original_sha256':sha(original.encode())})
source = {'schema':'hepta.cohort3072.descriptor-shape-source.v83',
    'status':'SOURCE_ONLY_NOT_BUILT_OR_RUN','files':files,
    'production_changes':['canonical decimal-string descriptor shape equality'],
    'old_1024_api_changed':False,'new_3072_cumulative_cap_changed':False,
    'new_tests':4,'existing_tests':12,'existing_test_fixture_shape_corrected':True,
    'audit_six_tests_preserved_not_selected':True,'native_patch_calls':0,'model_calls':0,
    'qualification_scope':'real cfg(test) descriptor parser plus admission; no production worker launch',
    'original_v82_result_sha256':'8d14dc5eac97eb0a90f7a358f11910ad59bc266fcf03a9c849a9c1093fce3c54'}
save(ROOT / 'SOURCE_CANDIDATE.json', enc(source))
print(json.dumps(source, sort_keys=True))
