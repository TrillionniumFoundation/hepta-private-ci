"""Create isolated V85 source proposals from exact retained V84/V76 sources.

No build, tests, provider, configuration change or native transaction is run.
The reviewed v1 cohort module itself is retained byte-for-byte.
"""
from pathlib import Path
import difflib
import hashlib
import json

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
CANDIDATE = ROOT / 'candidate'
DIFFS = ROOT / 'diffs'

def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(('source anchor count', old[:100], source.count(old)))
    return source.replace(old, new, 1)

def save(name, source, original=None):
    path = CANDIDATE / name
    if path.exists():
        raise FileExistsError(path)
    path.write_text(source)
    if original is not None:
        (DIFFS / (name + '.diff')).write_text(''.join(difflib.unified_diff(
            original.splitlines(True), source.splitlines(True),
            fromfile='retained/' + ('weight_artifact_cohort3072_v1.rs' if name == 'weight_artifact_hia_cohort_v1.rs' else name),
            tofile='candidate/' + name)))

def derive():
    original = (BASE / 'candidate/weight_artifact_cohort3072_v1.rs').read_text()
    source = original
    for old, new in [
        ('//! Separately versioned F32 storage cohort, at most 3072 elements in total.',
         '//! Separately versioned retained-HIA F32 cohort, at most 3072 total words.'),
        ('//! journal quotas. No effective BA, behavioral or model-incumbent authority.',
         '//! journal quotas. Adds original-owner/actual-word provenance only; no BA,\n//! behavioral, optimality or model-incumbent authority.'),
        ('const MAX_MEMBERS:', 'use super::hia_measurements_v1::{self as hia_words, OriginRequest, WordTarget};\nconst MAX_MEMBERS:'),
        ('pub struct PatchParams {\n', 'pub struct PatchParams {\n    pub hia_origin: OriginRequest,\n'),
        ('    plan_admission: Value,', '    proposal_plan_admission: Value,\n    hia_origin_admission: Value,'),
        ('wc3072v1_', 'whiav1_'),
        ('f32-3072-v1-', 'f32-hia-v1-'),
        ('hepta.weight.native-cohort3072.v1', 'hepta.weight.native-hia-cohort.v1'),
        ('hepta.weight.cohort3072-intent.v1', 'hepta.weight.hia-cohort-intent.v1'),
        ('hepta.weight.cohort3072-outcome.v1', 'hepta.weight.hia-cohort-outcome.v1'),
        ('hepta.weight.native-cohort3072-receipt.v1', 'hepta.weight.native-hia-cohort-receipt.v1'),
        ('hepta.weight.cohort3072-status.v1', 'hepta.weight.hia-cohort-status.v1'),
        ('include_bytes!("weight_artifact_cohort3072_v1.rs")', 'include_bytes!("weight_artifact_hia_cohort_v1.rs")'),
        ('manifest.plan_admission', 'manifest.proposal_plan_admission'),
        ('saved.plan_admission', 'saved.proposal_plan_admission'),
        ('"plan_admission":saved.proposal_plan_admission',
         '"proposal_plan_admission":saved.proposal_plan_admission,\n        "hia_origin_admission":saved.hia_origin_admission,\n        "hia_origin_status":"authenticated_at_admission_retained_record"'),
    ]:
        if old not in source:
            raise ValueError(('missing replacement', old))
        source = source.replace(old, new)
    source = replace_once(source, '    let admission = params.plan.validate(&map)?;',
        '    hia_words::validate_request(&params.hia_origin)?;\n    let admission = params.plan.validate(&map)?;')
    source = replace_once(source, '\t\t\tinclude_bytes!("weight_artifact.rs").as_slice(),',
        '\t\t\tinclude_bytes!("weight_artifact.rs").as_slice(),\n'
        '\t\t\tinclude_bytes!("hia_weight_origin_v1.rs").as_slice(),\n'
        '\t\t\tinclude_bytes!("hia_provider.rs").as_slice(),\n'
        '\t\t\tinclude_bytes!("weight_hia_measurements_v1.rs").as_slice(),')
    source = replace_once(source, '\trestored_sha: Option<String>,\n) -> Result<Value>',
        '\trestored_sha: Option<String>,\n    hia_origin_admission: Value,\n) -> Result<Value>')
    source = replace_once(source, '\tlet plan_admission = validate(&mut params)?;',
        '\tlet proposal_plan_admission = validate(&mut params)?;\n'
        '    validate_origin(&params, &hia_origin_admission, parent.as_deref(), restored_sha.as_deref())?;')
    source = replace_once(source, '\t\tplan_admission,',
        '\t\tproposal_plan_admission,\n        hia_origin_admission,')
    source = replace_once(source, '\tlet model = root.join(id).join("model.safetensors");',
        '    validate_origin(&manifest.request, &manifest.hia_origin_admission,\n'
        '        manifest.parent_artifact_id.as_deref(), manifest.restored_source_sha256.as_deref())?;\n'
        '    if let Some(parent_id) = &manifest.parent_artifact_id {\n'
        '        let parent_bytes = super::super::rea_files::read_private_bounded(\n'
        '            &root.join(parent_id).join("manifest.json"), &[root.to_owned()], MAX_MANIFEST_BYTES).await?;\n'
        '        let parent: CohortManifest = serde_json::from_value(\n'
        '            super::super::rea_evidence::parse_unique_json(&parent_bytes)?)?;\n'
        '        if digest(&parent_bytes) != manifest.hia_origin_admission["forward_manifest_sha256"]\n'
        '            || parent.artifact_id != *parent_id || manifest_id(&parent)? != *parent_id\n'
        '            || parent.parent_artifact_id.is_some()\n'
        '            || parent.target_sha256 != manifest.request.expected_sha256\n'
        '            || Some(parent.request.expected_sha256.as_str()) != manifest.restored_source_sha256.as_deref()\n'
        '            || parent.hia_origin_admission != manifest.hia_origin_admission["forward_origin"]\n'
        '        { bail!("retained HIA inverse differs from the original forward manifest"); }\n'
        '    }\n'
        '\tlet model = root.join(id).join("model.safetensors");')
    old = '''pub async fn patch(params: PatchParams) -> Result<String> {
	let config = super::super::runtime::runtime_config()?;
	let roots = config.controller_workspace_roots.clone();
	let state = config.state_dir.clone();
	let guards = super::cohort::owner_guards().await?;
	let operation =
		async move { apply_with_roots(params, &roots, &state, None, None).await };'''
    new = '''pub async fn patch(mut params: PatchParams) -> Result<String> {
	let config = super::super::runtime::runtime_config()?;
	let roots = config.controller_workspace_roots.clone();
	let state = config.state_dir.clone();
    validate(&mut params)?;
    let targets = targets(&params);
	let guards = super::cohort::owner_guards().await?;
	let operation = async move {
        let verified = hia_words::admit(&params.hia_origin, &params.expected_sha256, &targets, &roots).await?;
        apply_with_roots(params, &roots, &state, None, None, verified.into_record()).await
    };'''
    source = replace_once(source, old, new)
    source = replace_once(source, '\tlet mut request = saved.request;',
        '    let inverse_origin = json!({\n'
        '        "schema":"hepta.weight.hia-native-inverse.v1",\n'
        '        "kind":"native_inverse_of_authenticated_hia_forward",\n'
        '        "forward_artifact_id":saved.artifact_id,\n'
        '        "forward_manifest_sha256":digest(&serde_json::to_vec(&saved)?),\n'
        '        "forward_source_sha256":saved.request.expected_sha256,\n'
        '        "forward_target_sha256":saved.target_sha256,\n'
        '        "forward_origin":saved.hia_origin_admission,\n'
        '        "new_hia_execution":false,"inverse_words_hia_evaluated":false,\n'
        '        "behavior_quality_qualified":false,"production_eligible":false\n'
        '    });\n'
        '\tlet mut request = saved.request;')
    source = replace_once(source, '\t\tSome(original_sha),\n\t)', '\t\tSome(original_sha),\n        inverse_origin,\n\t)')
    source = replace_once(source, '#[cfg(test)]\n#[path = "weight_artifact_cohort3072_v1_tests.rs"]\nmod tests;',
        '#[cfg(test)]\n#[path = "weight_artifact_hia_cohort_v1_tests.rs"]\nmod tests;')
    helper = r'''
fn targets(params: &PatchParams) -> Vec<WordTarget> {
    params.members.iter().flat_map(|member| member.edits.iter().map(|edit| WordTarget {
        tensor_name: member.tensor_name.clone(), shape: member.expected_shape.clone(),
        index: edit.index, expected_hex: edit.expected_hex.clone(), replacement_hex: edit.replacement_hex.clone()
    })).collect()
}

// Neither forward nor inverse provenance is accepted as an RPC field. Forward
// records come from the sealed authenticated result; inverse records come from
// a complete private immutable forward manifest. Status rechecks retention,
// without claiming that it re-observed HIA or evaluated inverse/model quality.
fn validate_origin(params: &PatchParams, record: &Value, parent: Option<&str>, restored_sha: Option<&str>) -> Result<()> {
    match parent {
        None => {
            if restored_sha.is_some() { bail!("forward HIA cohort cannot claim inverse identity"); }
            hia_words::validate_retained(record, &params.hia_origin, &params.expected_sha256, &targets(params))
        }
        Some(parent) => {
            let original = restored_sha.context("inverse lost original source commitment")?;
            if !valid_id(parent) || record["schema"] != "hepta.weight.hia-native-inverse.v1"
                || record["kind"] != "native_inverse_of_authenticated_hia_forward"
                || record["forward_artifact_id"] != parent
                || record["forward_source_sha256"] != original
                || record["forward_target_sha256"] != params.expected_sha256
                || record["forward_manifest_sha256"].as_str().is_none_or(|s| !super::super::weight_config::valid_sha256(s))
                || record["new_hia_execution"] != false || record["inverse_words_hia_evaluated"] != false
                || record["behavior_quality_qualified"] != false || record["production_eligible"] != false
            { bail!("native inverse does not bind one authenticated forward artifact"); }
            let mut forward = targets(params);
            for target in &mut forward { std::mem::swap(&mut target.expected_hex, &mut target.replacement_hex); }
            hia_words::validate_retained(&record["forward_origin"], &params.hia_origin, original, &forward)
        }
    }
}

'''
    source = replace_once(source, 'fn represented_value(dtype:', helper + 'fn represented_value(dtype:')
    save('weight_artifact_hia_cohort_v1.rs', source, original)

    provider_path = Path('neuron_semantic_main_delta_v73/hia_native_interface_review_v76/source/hia_provider.rs')
    original = provider_path.read_text()
    source = replace_once(original, 'const SELFHOST_SCALAR_SHARED_DELIVERY:',
        '#[path = "hia_weight_origin_v1.rs"]\npub(crate) mod weight_origin_v1;\n\nconst SELFHOST_SCALAR_SHARED_DELIVERY:')
    save('hia_provider.rs', source, original)

    original = (BASE / 'candidate/weight_artifact.rs').read_text()
    source = replace_once(original, 'pub mod cohort3072_v1;',
        'pub mod cohort3072_v1;\n\n#[path = "weight_hia_measurements_v1.rs"]\npub(crate) mod hia_measurements_v1;\n\n#[path = "weight_artifact_hia_cohort_v1.rs"]\npub mod hia_cohort_v1;')
    source = replace_once(source, '\tlet root = state.join("weight-artifacts-v1");\n\tverify_private_directory(&root).await?;\n\tlet manifest = read_manifest_metadata',
        '\tif hia_cohort_v1::valid_id(id) {\n\t\treturn hia_cohort_v1::open_pinned(id, state).await;\n\t}\n\tlet root = state.join("weight-artifacts-v1");\n\tverify_private_directory(&root).await?;\n\tlet manifest = read_manifest_metadata')
    source = replace_once(source, '|| cohort3072_v1::valid_id(&name) {',
        '|| cohort3072_v1::valid_id(&name) || hia_cohort_v1::valid_id(&name) {')
    save('weight_artifact.rs', source, original)

    original = (BASE / 'candidate/server.rs').read_text()
    source = replace_once(original, '\t"weight_cohort3072_status_v1",',
        '\t"weight_cohort3072_status_v1",\n\t"weight_hia_cohort_patch",\n\t"weight_hia_cohort_restore",\n\t"weight_hia_cohort_status",')
    handlers = '''
    #[tool(
        title = "Create Retained HIA Word Cohort",
        annotations(read_only_hint = false, destructive_hint = false, idempotent_hint = true, open_world_hint = false),
        description = "Create one immutable F32 artifact from a previously completed HIA owner and its complete authenticated word measurements. Observes the original owner only; never dispatches HIA or allocates a replacement. Every sorted tensor/index/before/replacement word must match one actual native/VM return under the fixed F32 payload Core. At most 32 tensors and 3072 total words, unchanged owner fences, stored L2 budgets, 8 GiB/128 artifacts and shared 128 journal cap. This proves observed word provenance only, not optimization, effective-parent budget, behavioral quality, NDU improvement, or production adoption. On uncertainty observe the same request through weight_hia_cohort_status."
    )]
    async fn weight_hia_cohort_patch(&self, Parameters(params): Parameters<weight_artifact::hia_cohort_v1::PatchParams>) -> Result<String, String> {
        weight_artifact::hia_cohort_v1::patch(params).await.map_err(|error| error.to_string())
    }

    #[tool(
        title = "Restore Retained HIA Word Cohort",
        annotations(read_only_hint = false, destructive_hint = false, idempotent_hint = true, open_world_hint = false),
        description = "Create the exact immutable native inverse of one retained HIA-bound forward artifact. Reuses its retained provenance but does not claim that HIA evaluated the inverse words. Full inverse bytes must equal the original source SHA; old artifact and live model pointers remain untouched. Shares existing owner and cumulative quotas. Unknown results require observation of the same request identity."
    )]
    async fn weight_hia_cohort_restore(&self, Parameters(params): Parameters<weight_artifact::hia_cohort_v1::RestoreCohortParams>) -> Result<String, String> {
        weight_artifact::hia_cohort_v1::restore(params).await.map_err(|error| error.to_string())
    }

    #[tool(
        title = "Observe Retained HIA Word Cohort",
        annotations(read_only_hint = true, destructive_hint = false, idempotent_hint = true, open_world_hint = false),
        description = "Read only the original private cohort intent/outcome, complete immutable artifact and retained provenance record. Never invokes HIA, executes, republishes or repairs. A missing or partial observation remains UNKNOWN and does not authorize a new dispatch. Recorded HIA authentication is at admission, not a fresh provider observation. No model quality or production adoption claim."
    )]
    async fn weight_hia_cohort_status(&self, Parameters(params): Parameters<weight_artifact::hia_cohort_v1::StatusParams>) -> Result<String, String> {
        weight_artifact::hia_cohort_v1::status(params).await.map_err(|error| error.to_string())
    }

'''
    source = replace_once(source, '\t#[tool(\n\t\ttitle = "Native F32 Linear Forward",',
        handlers + '\t#[tool(\n\t\ttitle = "Native F32 Linear Forward",')
    save('server.rs', source, original)

    result = {'schema':'wsp601614.hia-join-source-derivation.v1',
        'source_only':True, 'builds':0, 'tests_run':0, 'native_calls':0, 'hia_calls':0,
        'files':[{'path':str(p), 'bytes':p.stat().st_size,
                  'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in sorted(CANDIDATE.glob('*.rs'))]}
    (ROOT/'DERIVATION_RESULT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,sort_keys=True))

if __name__ == '__main__': derive()
