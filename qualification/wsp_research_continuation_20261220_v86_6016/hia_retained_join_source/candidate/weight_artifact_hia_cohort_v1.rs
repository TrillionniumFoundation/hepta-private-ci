// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Separately versioned retained-HIA F32 cohort, at most 3072 total words.
//! Shares existing owner fence, permits, store lock, 8 GiB / 128 artifact and
//! journal quotas. Adds original-owner/actual-word provenance only; no BA,
//! behavioral, optimality or model-incumbent authority.
use super::*;
use std::collections::BTreeSet;
use super::edit_plan_v1::{TensorMapEntry, WeightEditPlan};
use super::hia_measurements_v1::{self as hia_words, OriginRequest, WordTarget};
const MAX_MEMBERS: usize = 32;
const MAX_EDITS: usize = 3072;
// Explicit new cap; all old manifest readers and limits remain unchanged.
const MAX_MANIFEST_BYTES: u64 = 1024 * 1024;
const MAX_REQUEST_BYTES: u64 = 512 * 1024;
const JOURNAL_LIMIT: usize = 128;

#[derive(Clone, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct Member {
    pub tensor_name: String,
    pub expected_shape: Vec<u64>,
    pub edits: Vec<ExactElementEdit>,
    /// Stored-parameter L2; never an effective BA budget.
    pub maximum_stored_update_l2_norm: f64,
}
#[derive(Clone, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct PatchParams {
    pub hia_origin: OriginRequest,
    pub request_id: String,
    pub path: String,
    pub expected_sha256: String,
    pub plan: WeightEditPlan,
    /// At most 32 unique F32 tensors, 3072 elements TOTAL.
    pub members: Vec<Member>,
    pub maximum_stored_update_l2_norm: f64,
}
#[derive(Clone, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct RestoreCohortParams { pub request_id: String, pub artifact_id: String }
#[derive(Clone, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct StatusParams { pub request_id: String }
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CohortManifest {
    schema: String,
    artifact_id: String,
    request: PatchParams,
    source_size_bytes: u64,
    target_sha256: String,
    patches: Vec<TensorPatch>,
    stored_parameter_global_budget: Value,
    member_stored_budgets: Vec<Value>,
    proposal_plan_admission: Value,
    hia_origin_admission: Value,
    parent_artifact_id: Option<String>,
    restored_source_sha256: Option<String>,
    changed_bytes: u64,
}
#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Intent { schema: String, request_digest: String, artifact_id: String, manifest_sha256: String }

pub(super) fn valid_id(id: &str) -> bool {
	id.strip_prefix("whiav1_")
		.is_some_and(super::super::weight_config::valid_sha256)
}

fn digest(bytes: &[u8]) -> String {
	hex(&Sha256::digest(bytes))
}

fn manifest_id(manifest: &CohortManifest) -> Result<String> {
	let mut value = serde_json::to_value(manifest)?;
	value
		.as_object_mut()
		.ok_or_else(|| anyhow!("cohort manifest must be an object"))?
		.remove("artifact_id");
	Ok(format!("whiav1_{}", digest(&serde_json::to_vec(&value)?)))
}

fn validate(params: &mut PatchParams) -> Result<Value> {
    let valid = super::super::weight_config::valid_sha256;
    if !valid(&params.request_id) || !valid(&params.expected_sha256)
        || params.path.is_empty() || params.path.len() > 4096
    { bail!("cohort3072 requires exact request/source identities and bounded path"); }
    if params.members.is_empty() || params.members.len() > MAX_MEMBERS {
        bail!("cohort3072 requires 1..32 unique tensors");
    }
    super::super::weight_norm::validate_radius(params.maximum_stored_update_l2_norm)?;
    params.members.sort_by(|a, b| a.tensor_name.cmp(&b.tensor_name));
    let mut names = BTreeSet::new();
    let mut count = 0_usize;
    let mut map = Vec::new();
    for member in &mut params.members {
        if member.tensor_name.is_empty() || member.tensor_name.len() > 256
            || !names.insert(member.tensor_name.clone())
        { bail!("cohort3072 tensor names must be unique; sharding is forbidden"); }
        if member.edits.is_empty() || member.edits.len() > MAX_EDITS {
            bail!("cohort3072 member requires 1..3072 elements");
        }
        count = count.checked_add(member.edits.len()).ok_or_else(|| anyhow!("edit count overflow"))?;
        if count > MAX_EDITS { bail!("cohort3072 cumulative total exceeds 3072"); }
        if member.expected_shape.is_empty() || member.expected_shape.len() > 8 {
            bail!("cohort3072 requires 1..8 exact dimensions");
        }
        let elements = member.expected_shape.iter().try_fold(1_u64, |n, dim| {
            if *dim == 0 { bail!("empty cohort3072 dimension"); }
            n.checked_mul(*dim).ok_or_else(|| anyhow!("shape overflow"))
        })?;
        if elements.checked_mul(4).is_none_or(|bytes| bytes > MAX_MODEL_BYTES) {
            bail!("cohort3072 tensor exceeds source-file cap");
        }
        member.edits.sort_by_key(|edit| edit.index);
        if member.edits.windows(2).any(|pair| pair[0].index == pair[1].index)
            || member.edits.iter().any(|edit| edit.index >= elements
                || edit.expected_hex.len() != 8 || edit.replacement_hex.len() != 8)
        { bail!("cohort3072 requires distinct in-range indices and F32 words"); }
        super::super::weight_norm::validate_radius(member.maximum_stored_update_l2_norm)?;
        map.push(TensorMapEntry { tensor_name: member.tensor_name.clone(),
            dtype: "F32", shape: member.expected_shape.clone() });
    }
    hia_words::validate_request(&params.hia_origin)?;
    let admission = params.plan.validate(&map)?;
    if serde_json::to_vec(params)?.len() as u64 > MAX_REQUEST_BYTES {
        bail!("cohort3072 request exceeds explicit 512 KiB bound");
    }
    Ok(admission)
}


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

fn represented_value(dtype: &str, value: &str) -> Result<f32> {
    if dtype != "F32" { bail!("cohort3072 storage budget is F32-only"); }
    let raw = weight_tensor::unhex(value)?;
    let value = f32::from_le_bytes(raw.try_into().map_err(|_| anyhow!("invalid F32 word"))?);
    if !value.is_finite() { bail!("cohort3072 rejects nonfinite F32"); }
    Ok(value)
}

fn combined_changes(patches: &[TensorPatch]) -> Result<Vec<ByteChange>> {
	let mut changes: Vec<_> = patches
		.iter()
		.flat_map(|patch| patch.changes.iter().cloned())
		.collect();
	changes.sort_by_key(|change| change.file_offset);
	for pair in changes.windows(2) {
		let end = pair[0]
			.file_offset
			.checked_add((pair[0].expected_hex.len() / 2) as u64)
			.ok_or_else(|| anyhow!("cohort byte range overflow"))?;
		if end > pair[1].file_offset {
			bail!("cohort members overlap in checkpoint storage");
		}
	}
	Ok(changes)
}

async fn read_exact_record(path: &Path, root: &Path, expected: &[u8]) -> Result<()> {
	let bytes =
		super::super::rea_files::read_private_bounded(path, &[root.to_owned()], MAX_MANIFEST_BYTES)
			.await?;
	if bytes != expected {
		bail!("cohort immutable record conflicts with this request");
	}
	Ok(())
}

async fn write_record(directory: &Path, name: &str, bytes: &[u8]) -> Result<()> {
	let destination = directory.join(name);
	if tokio::fs::symlink_metadata(&destination).await.is_ok() {
		return read_exact_record(&destination, directory, bytes).await;
	}
	// A partial temporary record cannot authorize any publication. Only the
	// atomically renamed and fsynced intent is an admitted operation.
	let temporary = directory.join(format!(".pending-{name}"));
	if let Ok(metadata) = tokio::fs::symlink_metadata(&temporary).await {
		if !metadata.is_file() || metadata.file_type().is_symlink() {
			bail!("invalid cohort journal temporary entry");
		}
		#[cfg(unix)]
		{
			use std::os::unix::fs::MetadataExt;
			if metadata.nlink() != 1
				|| metadata.uid() != unsafe { libc::geteuid() }
				|| metadata.mode() & 0o777 != 0o600
			{
				bail!("cohort journal temporary record must be private and singly linked");
			}
		}
		tokio::fs::remove_file(&temporary).await?;
	}
	let mut file = create_private(&temporary).await?;
	file.write_all(bytes).await?;
	file.sync_all().await?;
	drop(file);
	rename_exclusive(&temporary, &destination).await?;
	tokio::fs::File::open(directory).await?.sync_all().await?;
	read_exact_record(&destination, directory, bytes).await
}

async fn journal_directory(state: &Path, request_id: &str) -> Result<PathBuf> {
	let root = state.join("weight-cohort-journal-v1");
	private_directory(&root).await?;
	let destination = root.join(format!("f32-hia-v1-{request_id}"));
	if tokio::fs::symlink_metadata(&destination).await.is_err() {
		let mut entries = tokio::fs::read_dir(&root).await?;
		let mut count = 0usize;
		while let Some(entry) = entries.next_entry().await? {
			verify_private_directory(&entry.path()).await?;
			count += 1;
			if count >= JOURNAL_LIMIT {
				bail!("cohort journal admission budget exhausted");
			}
		}
	}
	private_directory(&destination).await?;
	tokio::fs::File::open(&root).await?.sync_all().await?;
	tokio::fs::File::open(state).await?.sync_all().await?;
	Ok(destination)
}

async fn read_cohort(root: &Path, id: &str) -> Result<CohortManifest> {
	if !valid_id(id) {
		bail!("invalid native cohort artifact identity");
	}
	verify_private_directory(&root.join(id)).await?;
	let bytes = super::super::rea_files::read_private_bounded(
		&root.join(id).join("manifest.json"),
		&[root.to_owned()],
		MAX_MANIFEST_BYTES,
	)
	.await?;
	let mut manifest: CohortManifest =
		serde_json::from_value(super::super::rea_evidence::parse_unique_json(&bytes)?)?;
	if manifest.schema != "hepta.weight.native-hia-cohort.v1"
		|| manifest.artifact_id != id
		|| manifest_id(&manifest)? != id
		|| manifest.source_size_bytes > MAX_MODEL_BYTES
	{
		bail!("cohort manifest identity is inconsistent");
	}
	if validate(&mut manifest.request)? != manifest.proposal_plan_admission {
		bail!("retained plan admission differs from native gate");
	}
    validate_origin(&manifest.request, &manifest.hia_origin_admission,
        manifest.parent_artifact_id.as_deref(), manifest.restored_source_sha256.as_deref())?;
    if let Some(parent_id) = &manifest.parent_artifact_id {
        let parent_bytes = super::super::rea_files::read_private_bounded(
            &root.join(parent_id).join("manifest.json"), &[root.to_owned()], MAX_MANIFEST_BYTES).await?;
        let parent: CohortManifest = serde_json::from_value(
            super::super::rea_evidence::parse_unique_json(&parent_bytes)?)?;
        if digest(&parent_bytes) != manifest.hia_origin_admission["forward_manifest_sha256"]
            || parent.artifact_id != *parent_id || manifest_id(&parent)? != *parent_id
            || parent.parent_artifact_id.is_some()
            || parent.target_sha256 != manifest.request.expected_sha256
            || Some(parent.request.expected_sha256.as_str()) != manifest.restored_source_sha256.as_deref()
            || parent.hia_origin_admission != manifest.hia_origin_admission["forward_origin"]
        { bail!("retained HIA inverse differs from the original forward manifest"); }
    }
	let model = root.join(id).join("model.safetensors");
	let (mut file, before) =
		super::super::rea_files::open_confined(&model, &[root.to_owned()]).await?;
	#[cfg(unix)]
	{
		use std::os::unix::fs::MetadataExt;
		if before.nlink() != 1
			|| before.uid() != unsafe { libc::geteuid() }
			|| before.mode() & 0o777 != 0o600
		{
			bail!("retained cohort must be private, owned and singly linked");
		}
	}
	if before.len() != manifest.source_size_bytes
		|| file_hash(&mut file, before.len()).await? != manifest.target_sha256
	{
		bail!("cohort model failed complete readback verification");
	}
	unchanged(&before, &file.metadata().await?)?;
	Ok(manifest)
}

async fn reset_stage(
	stage: &Path,
	manifest_bytes: &[u8],
	root: &Path,
	incoming: u64,
) -> Result<()> {
	if tokio::fs::symlink_metadata(stage).await.is_ok() {
		verify_private_directory(stage).await?;
		let mut entries = tokio::fs::read_dir(stage).await?;
		while let Some(entry) = entries.next_entry().await? {
			let name = entry.file_name();
			if name != "manifest.json"
				&& name != "model.safetensors"
				&& name != ".pending-manifest.json"
			{
				bail!("interrupted cohort stage contains an unowned entry");
			}
			let meta = tokio::fs::symlink_metadata(entry.path()).await?;
			if !meta.is_file() || meta.file_type().is_symlink() {
				bail!("invalid interrupted cohort stage member");
			}
			#[cfg(unix)]
			{
				use std::os::unix::fs::MetadataExt;
				if meta.nlink() != 1
					|| meta.mode() & 0o777 != 0o600
					|| meta.uid() != unsafe { libc::geteuid() }
				{
					bail!("interrupted cohort stage must contain private single-link files");
				}
			}
		}
		if tokio::fs::try_exists(stage.join("manifest.json")).await? {
			read_exact_record(&stage.join("manifest.json"), stage, manifest_bytes).await?;
		}
		tokio::fs::remove_dir_all(stage).await?;
	}
	quota(root, incoming).await?;
	private_directory(stage).await?;
	write_record(stage, "manifest.json", manifest_bytes).await
}

fn intent_for(manifest: &CohortManifest, roots: &[PathBuf], state: &Path) -> Result<Intent> {
	let implementation = digest(
		&[
			include_bytes!("weight_artifact_hia_cohort_v1.rs").as_slice(),
			include_bytes!("weight_artifact_cohort.rs").as_slice(),
			include_bytes!("weight_edit_plan_v1.rs").as_slice(),
			include_bytes!("weight_tensor_cohort3072_v1.rs").as_slice(),
			include_bytes!("weight_norm_cohort3072_v1.rs").as_slice(),
			include_bytes!("weight_artifact.rs").as_slice(),
			include_bytes!("hia_weight_origin_v1.rs").as_slice(),
			include_bytes!("hia_provider.rs").as_slice(),
			include_bytes!("weight_hia_measurements_v1.rs").as_slice(),
			include_bytes!("weight_tensor.rs").as_slice(),
			include_bytes!("weight_norm.rs").as_slice(),
		]
		.concat(),
	);
	Ok(Intent {
		schema: "hepta.weight.hia-cohort-intent.v1".into(),
		request_digest: digest(&serde_json::to_vec(
			&json!({"request":manifest.request,"roots":roots,"state":state,"implementation":implementation,"parent":manifest.parent_artifact_id,"restored_sha":manifest.restored_source_sha256}),
		)?),
		artifact_id: manifest.artifact_id.clone(),
		manifest_sha256: digest(&serde_json::to_vec(manifest)?),
	})
}

async fn apply_with_roots(
	mut params: PatchParams,
	roots: &[PathBuf],
	state: &Path,
	parent: Option<String>,
	restored_sha: Option<String>,
    hia_origin_admission: Value,
) -> Result<Value> {
	if !cfg!(target_os = "linux") {
		bail!("native cohort publication requires Linux");
	}
	let proposal_plan_admission = validate(&mut params)?;
    validate_origin(&params, &hia_origin_admission, parent.as_deref(), restored_sha.as_deref())?;
	let (mut source, before) =
		super::super::rea_files::open_confined(Path::new(&params.path), roots).await?;
	if before.len() > MAX_MODEL_BYTES {
		bail!("cohort source exceeds the native 2 GiB cap");
	}
	let mut patches = Vec::new();
	let mut pairs = Vec::new();
	let mut member_budgets = Vec::new();
	for member in &params.members {
		let report =
			super::super::rea_model::inspect_tensor_descriptor(&mut source, &member.tensor_name)
				.await?;
		let patch = weight_tensor::cohort3072_v1::prepare(
			&params.expected_sha256, &member.tensor_name,
			&member.expected_shape, &member.edits, &report,
		)?;
		let local = patch
			.changes
			.iter()
			.map(|change| {
				Ok((
					represented_value(&patch.dtype, &change.expected_hex)?,
					represented_value(&patch.dtype, &change.replacement_hex)?,
				))
			})
			.collect::<Result<Vec<_>>>()?;
		let budget = super::super::weight_norm::cohort3072_v1::check_pairs(
			local.iter().copied(),
			member.maximum_stored_update_l2_norm,
		)?;
		if !budget.within_budget {
			bail!("cohort member exceeds its exact update budget");
		}
		member_budgets.push(serde_json::to_value(budget)?);
		pairs.extend(local);
		patches.push(patch);
	}
	let global = super::super::weight_norm::cohort3072_v1::check_pairs(pairs, params.maximum_stored_update_l2_norm)?;
	if !global.within_budget {
		bail!("cohort exceeds its single exact global update budget");
	}
	let changes = combined_changes(&patches)?;
	let (source_sha, target_sha, changed) =
		transform_changes(&mut source, None, &changes, before.len()).await?;
	unchanged(&before, &source.metadata().await?)?;
	if source_sha != params.expected_sha256
		|| restored_sha.as_ref().is_some_and(|sha| sha != &target_sha)
	{
		bail!("cohort base compare failed or inverse failed original checkpoint identity");
	}
	let mut manifest = CohortManifest {
		schema: "hepta.weight.native-hia-cohort.v1".into(),
		artifact_id: String::new(),
		request: params,
		source_size_bytes: before.len(),
		target_sha256: target_sha,
		patches,
		stored_parameter_global_budget: serde_json::to_value(global)?,
		member_stored_budgets: member_budgets,
		proposal_plan_admission,
        hia_origin_admission,
		parent_artifact_id: parent,
		restored_source_sha256: restored_sha,
		changed_bytes: changed,
	};
	manifest.artifact_id = manifest_id(&manifest)?;
	let manifest_bytes = serde_json::to_vec(&manifest)?;
	if manifest_bytes.len() as u64 > MAX_MANIFEST_BYTES {
		bail!("cohort manifest exceeds the new profile 1 MiB cap");
	}
	let root = store_root(state).await?;
	let _lock = lock_store(&root).await?;
	unchanged(&before, &source.metadata().await?)?;
	let journal = journal_directory(state, &manifest.request.request_id).await?;
	let intent = intent_for(&manifest, roots, state)?;
	let intent_bytes = serde_json::to_vec(&intent)?;
	write_record(&journal, "intent.json", &intent_bytes).await?;
	let completed = tokio::fs::symlink_metadata(journal.join("outcome.json"))
		.await
		.is_ok();
	let destination = root.join(&manifest.artifact_id);
	let reused = tokio::fs::symlink_metadata(&destination).await.is_ok();
	if completed && !reused {
		bail!("published cohort is missing; journal forbids replay of completed publication");
	}
	if reused {
		let saved = read_cohort(&root, &manifest.artifact_id).await?;
		if serde_json::to_vec(&saved)? != manifest_bytes {
			bail!("retained cohort differs from admitted intent");
		}
	} else {
		let stage = root.join(format!(".pending-cohort-{}", manifest.artifact_id));
		// The only resettable stage is named by this retained intent under the
		// same owner lock. Pending directories still consume the shared quota.
		reset_stage(
			&stage,
			&manifest_bytes,
			&root,
			before.len() + MAX_MANIFEST_BYTES,
		)
		.await?;
		let mut output = create_private(&stage.join("model.safetensors")).await?;
		let (source_sha, target_sha, changed) =
			transform_changes(&mut source, Some(&mut output), &changes, before.len()).await?;
		unchanged(&before, &source.metadata().await?)?;
		if source_sha != manifest.request.expected_sha256
			|| target_sha != manifest.target_sha256
			|| changed != manifest.changed_bytes
		{
			bail!("cohort source changed during the transaction; no group was published");
		}
		output.sync_all().await?;
		drop(output);
		tokio::fs::File::open(&stage).await?.sync_all().await?;
		rename_exclusive(&stage, &destination).await?;
		tokio::fs::File::open(&root).await?.sync_all().await?;
	}
	tokio::fs::File::open(&root).await?.sync_all().await?;
	let saved = read_cohort(&root, &manifest.artifact_id).await?;
	if serde_json::to_vec(&saved)? != manifest_bytes {
		bail!("cohort post-publication readback disagrees");
	}
	let outcome = serde_json::to_vec(
		&json!({"schema":"hepta.weight.hia-cohort-outcome.v1","intent":intent,"target_sha256":saved.target_sha256,"all_members_verified":true}),
	)?;
	write_record(&journal, "outcome.json", &outcome).await?;
	unchanged(&before, &source.metadata().await?)?;
	Ok(
		json!({"schema":"hepta.weight.native-hia-cohort-receipt.v1","artifact_id":saved.artifact_id,
		"artifact_path":destination.join("model.safetensors"),"manifest_path":destination.join("manifest.json"),
		"journal_path":journal,"source_sha256":saved.request.expected_sha256,"sha256":saved.target_sha256,
		"changed_bytes":saved.changed_bytes,"members":saved.patches.len(),"stored_parameter_global_budget":saved.stored_parameter_global_budget,
		"storage_factor_delta_squared":{"status":"verified_exact_stored_F32_difference",
		"units_hex":saved.stored_parameter_global_budget["squared_update_units_hex"],"unit_exponent":-298},
		"effective_parent_delta_squared":{"status":"not_evaluated"},
		"behavior_quality":{"status":"not_evaluated","qualified":false},
		"proposal_plan_admission":saved.proposal_plan_admission,
        "hia_origin_admission":saved.hia_origin_admission,
        "hia_origin_status":"authenticated_at_admission_retained_record",
		"training_policy":saved.request.plan.training_policy,"effective_weight_budget_verified":false,
		"optimizer_state_migrated":false,"all_members_verified":true,"reused":reused,
		"recovered_publication":reused && !completed,"source_modified":false,
		"incumbent_pointer_modified":false,"production_eligible":false,"behavior_evaluated":false}),
	)
}

pub(super) async fn open_pinned(
	id: &str,
	state: &Path,
) -> Result<(tokio::fs::File, std::fs::Metadata, String)> {
	let root = state.join("weight-artifacts-v1");
	verify_private_directory(&root).await?;
	let saved = read_cohort(&root, id).await?;
	let (file, metadata) =
		super::super::rea_files::open_confined(&root.join(id).join("model.safetensors"), &[root])
			.await?;
	Ok((file, metadata, saved.target_sha256))
}

// The spawned transaction owns BOTH the concurrency permit and the effect
// fence. Dropping/timing out the RPC join cannot drop either guard while an
// uncancellable renameat2 worker can still execute. No abort handle is exposed.
async fn retained_transaction<G, F>(guard: G, operation: F) -> Result<Value>
where
	G: Send + 'static,
	F: std::future::Future<Output = Result<Value>> + Send + 'static,
{
	tokio::spawn(async move {
		let _guard = guard;
		operation.await
	})
	.await
	.context("cohort owner task failed; reconcile the same request")?
}

pub async fn patch(mut params: PatchParams) -> Result<String> {
	let config = super::super::runtime::runtime_config()?;
	let roots = config.controller_workspace_roots.clone();
	let state = config.state_dir.clone();
    validate(&mut params)?;
    let targets = targets(&params);
	let guards = super::cohort::owner_guards().await?;
	let operation = async move {
        let verified = hia_words::admit(&params.hia_origin, &params.expected_sha256, &targets, &roots).await?;
        apply_with_roots(params, &roots, &state, None, None, verified.into_record()).await
    };
	let result = tokio::time::timeout(Duration::from_secs(300), retained_transaction(guards, operation))
		.await.context("cohort response deadline exceeded; the admitted owner task may still finish; reconcile only the same request identity")??;
	Ok(serde_json::to_string(&result)?)
}

async fn restore_with_state(params: RestoreCohortParams, state: &Path) -> Result<Value> {
	if !super::super::weight_config::valid_sha256(&params.request_id) {
		bail!("invalid cohort3072 restore request identity");
	}
	let root = store_root(state).await?;
	let saved = read_cohort(&root, &params.artifact_id).await?;
	if saved.parent_artifact_id.is_some() {
		bail!("a restored cohort cannot be restored again");
	}
    let inverse_origin = json!({
        "schema":"hepta.weight.hia-native-inverse.v1",
        "kind":"native_inverse_of_authenticated_hia_forward",
        "forward_artifact_id":saved.artifact_id,
        "forward_manifest_sha256":digest(&serde_json::to_vec(&saved)?),
        "forward_source_sha256":saved.request.expected_sha256,
        "forward_target_sha256":saved.target_sha256,
        "forward_origin":saved.hia_origin_admission,
        "new_hia_execution":false,"inverse_words_hia_evaluated":false,
        "behavior_quality_qualified":false,"production_eligible":false
    });
	let mut request = saved.request;
	request.request_id = params.request_id;
	request.path = root
		.join(&params.artifact_id)
		.join("model.safetensors")
		.to_string_lossy()
		.into_owned();
	let original_sha = request.expected_sha256.clone();
	request.expected_sha256 = saved.target_sha256;
	for member in &mut request.members {
		for edit in &mut member.edits {
			std::mem::swap(&mut edit.expected_hex, &mut edit.replacement_hex);
		}
	}
	apply_with_roots(
		request,
		&[root],
		state,
		Some(params.artifact_id),
		Some(original_sha),
        inverse_origin,
	)
	.await
}

pub async fn restore(params: RestoreCohortParams) -> Result<String> {
	let state = super::super::runtime::runtime_config()?.state_dir.clone();
	let guards = super::cohort::owner_guards().await?;
	let operation = async move { restore_with_state(params, &state).await };
	let result = tokio::time::timeout(Duration::from_secs(300), retained_transaction(guards, operation))
		.await.context("cohort restore response deadline exceeded; the owner task may still finish; reconcile only the same request identity")??;
	Ok(serde_json::to_string(&result)?)
}

async fn observed_private_directory(path: &Path) -> Result<bool> {
    match tokio::fs::symlink_metadata(path).await {
        Ok(_) => { verify_private_directory(path).await?; Ok(true) }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(false),
        Err(error) => Err(error.into()),
    }
}

/// Pure observation. In particular, this never calls patch, restore,
/// journal_directory, reset_stage, write_record or any HIA provider entry.
async fn status_with_state(params: StatusParams, roots: &[PathBuf], state: &Path) -> Result<Value> {
    if !super::super::weight_config::valid_sha256(&params.request_id) {
        bail!("invalid cohort3072 observation request identity");
    }
    let unknown = |observation: &str| json!({
        "schema":"hepta.weight.hia-cohort-status.v1",
        "request_id":params.request_id,
        "observation":observation,
        "completed":false,
        "historical_execution":"unknown",
        "new_dispatch_authorized":false,
        "recovery_performed":false
    });
    let root = state.join("weight-artifacts-v1");
    if !observed_private_directory(&root).await? {
        return Ok(unknown("owner_store_absent_this_read"));
    }
    let _lock = lock_store(&root).await?;
    let journal_root = state.join("weight-cohort-journal-v1");
    if !observed_private_directory(&journal_root).await? {
        return Ok(unknown("journal_root_absent_this_read"));
    }
    let journal = journal_root.join(format!("f32-hia-v1-{}", params.request_id));
    if !observed_private_directory(&journal).await? {
        return Ok(unknown("request_journal_absent_this_read"));
    }
    let intent_path = journal.join("intent.json");
    match tokio::fs::symlink_metadata(&intent_path).await {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            return Ok(unknown("immutable_intent_absent_this_read"));
        }
        Err(error) => return Err(error.into()),
        Ok(_) => {}
    }
    let raw = super::super::rea_files::read_private_bounded(
        &intent_path, &[journal.clone()], MAX_MANIFEST_BYTES).await?;
    let intent: Intent = serde_json::from_value(super::super::rea_evidence::parse_unique_json(&raw)?)?;
    if intent.schema != "hepta.weight.hia-cohort-intent.v1"
        || !valid_id(&intent.artifact_id)
        || !super::super::weight_config::valid_sha256(&intent.request_digest)
        || !super::super::weight_config::valid_sha256(&intent.manifest_sha256)
        || raw != serde_json::to_vec(&intent)?
    {
        bail!("retained cohort3072 intent is invalid");
    }
    let outcome_path = journal.join("outcome.json");
    let completed = match tokio::fs::symlink_metadata(&outcome_path).await {
        Ok(_) => true,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => false,
        Err(error) => return Err(error.into()),
    };
    if !observed_private_directory(&root.join(&intent.artifact_id)).await? {
        if completed { bail!("completed cohort3072 artifact is missing; no replay authorized"); }
        return Ok(unknown("intent_retained_publication_unresolved"));
    }
    let saved = read_cohort(&root, &intent.artifact_id).await?;
    if saved.request.request_id != params.request_id
        || digest(&serde_json::to_vec(&saved)?) != intent.manifest_sha256
    {
        bail!("retained cohort3072 intent and complete manifest disagree");
    }
    let admitted_roots = if saved.parent_artifact_id.is_some() { vec![root.clone()] } else { roots.to_vec() };
    if intent_for(&saved, &admitted_roots, state)? != intent {
        bail!("retained intent differs from its exact source/profile/owner-root binding");
    }
    if completed {
        let expected = serde_json::to_vec(&json!({
            "schema":"hepta.weight.hia-cohort-outcome.v1", "intent":intent,
            "target_sha256":saved.target_sha256, "all_members_verified":true
        }))?;
        read_exact_record(&outcome_path, &journal, &expected).await?;
    }
    Ok(json!({
        "schema":"hepta.weight.hia-cohort-status.v1",
        "request_id":params.request_id,
        "observation":if completed {"completed_and_full_artifact_verified"} else {"published_without_retained_outcome"},
        "completed":completed,
        "artifact_id":saved.artifact_id,
        "sha256":saved.target_sha256,
        "manifest_sha256":intent.manifest_sha256,
		"storage_factor_delta_squared":{"status":"retained_exact_stored_F32_difference",
		"units_hex":saved.stored_parameter_global_budget["squared_update_units_hex"],"unit_exponent":-298},
		"effective_parent_delta_squared":{"status":"not_evaluated"},
		"behavior_quality":{"status":"not_evaluated","qualified":false},
        "proposal_plan_admission":saved.proposal_plan_admission,
        "hia_origin_admission":saved.hia_origin_admission,
        "hia_origin_status":"authenticated_at_admission_retained_record",
        "all_artifact_bytes_verified":true,
        "new_dispatch_authorized":false,
        "recovery_performed":false,
        "production_eligible":false
    }))
}

pub async fn status(params: StatusParams) -> Result<String> {
    let config = super::super::runtime::runtime_config()?;
    let state = config.state_dir.clone();
    let roots = config.controller_workspace_roots.clone();
    let result = tokio::time::timeout(Duration::from_secs(300), status_with_state(params, &roots, &state))
        .await.context("cohort3072 observation deadline exceeded; original history is unchanged")??;
    Ok(serde_json::to_string(&result)?)
}

#[cfg(test)]
#[path = "weight_artifact_hia_cohort_v1_tests.rs"]
mod tests;

