// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Pinned HIA tools over the existing durable native process owner.
//!
//! The administrator selects one installation and private operator namespace.
//! Model arguments never select an executable, host, storage root or authority.
//! Exact retries observe the original job. Even a first-call race uses native's
//! no-relaunch entry path; a timeout or incomplete report cannot become success.

use anyhow::{bail, Context, Result};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;

use super::hia_contract::{self, sha256, ContractView, MAX_WORKER_BYTES};
use super::runtime::config::{runtime_config, valid_name, Platform, RuntimeConfig};
use super::runtime::jobs::ProcessStartParams;

#[path = "hia_legacy_observation.rs"]
mod legacy_observation;
pub use legacy_observation::LegacyObservationProfile;

#[path = "hia_original_observation.rs"]
pub(super) mod original_observation;

#[path = "hia_module_source_registry.rs"]
mod module_source_registry;

#[path = "hia_macos_scalar_provider.rs"]
mod macos_scalar;
pub use macos_scalar::OrdinaryExecutionMode;
#[path = "hia_linux_owned_provider.rs"]
mod linux_owned;
pub use linux_owned::{LinuxOwnedAccess, LinuxOwnedOperator};

pub(super) fn validate_legacy_observation(config: &RuntimeConfig) -> Result<()> {
	legacy_observation::validate_selection(config)
}

const SELFHOST_SCALAR_SHARED_DELIVERY: &str = "selfhost-scalar-shared-v1";
const SELFHOST_SCALAR_SHARED_EXECUTION: &str = "selfhost-scalar-shared-execution-v1";
const SELFHOST_SCALAR_LEAF_DELIVERY: &str = "selfhost-scalar-leaf-v1";
const SELFHOST_SCALAR_LEAF_EXECUTION: &str = "selfhost-scalar-leaf-execution-v1";

// This reviewed catalogue already admitted complete source owners. Retaining it
// must not erase their original capability or grant it to older catalogues.
#[cfg(all(test, not(hia_c703_native_contract)))]
const COMPLETE_PIPELINE_SOURCE_V1_CATALOG_SHA256: &str =
	"4a5af01c70c6b7ff4161b9c359698aa60c591b4f34b0904aaffcd9528c398abf";
const SCALAR_CALL_REFINEMENT_METHOD: &str = "independent_scalar_call_supplied_elf_validation";
const SCALAR_CALL_REFINEMENT_CHECKER: &str = "hepta.hia_safe_core.validate_safe_core_artifact";
const SCALAR_CALL_EQUIVALENCE_METHOD: &str = "independent_scalar_call_core_equivalence";

const HOSTED_ARM64_SUPPLIED_OBJECT_METHOD: &str = "arm64-scalar-supplied-object-smt-v1";
const HOSTED_ARM64_SUPPLIED_OBJECT_CHECKER: &str = "hepta.hia_arm64_object_validation._validate";

/// Finite hosted object producers selected by the operator, never by a tool caller.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum HostedScalarObjectProfile {
	#[serde(rename = "hepta.hia.program.macos-arm64-scalar-object-hosted.v1")]
	MacosArm64ScalarV1,
	#[serde(rename = "hepta.hia.program.android-arm64-scalar-object-hosted.v1")]
	AndroidArm64ScalarV1,
}

impl HostedScalarObjectProfile {
	fn as_str(self) -> &'static str {
		match self {
			Self::MacosArm64ScalarV1 => "hepta.hia.program.macos-arm64-scalar-object-hosted.v1",
			Self::AndroidArm64ScalarV1 => "hepta.hia.program.android-arm64-scalar-object-hosted.v1",
		}
	}

	fn target_triple(self) -> &'static str {
		match self {
			Self::MacosArm64ScalarV1 => "arm64-apple-macos13",
			Self::AndroidArm64ScalarV1 => "aarch64-linux-android",
		}
	}

	fn object_format(self) -> &'static str {
		match self {
			Self::MacosArm64ScalarV1 => "MACHO64",
			Self::AndroidArm64ScalarV1 => "ELF64",
		}
	}
}

/// Versioned HIA component owners, selected only by the operator.
/// The v3 raw-intake path is distinct from already hosted dict/Program snapshots.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum HostedScalarObjectOwnerProfile {
	#[serde(rename = "hepta.hia.program.arm64-scalar-hia-lowering-object.v1")]
	NativeLoweringV1,
	#[serde(rename = "hepta.hia.program.arm64-scalar-hia-lowering-object.v2")]
	NativeCoreLoweringV2,
	#[serde(rename = "hepta.hia.program.arm64-scalar-hia-lowering-object.v3")]
	NativeJsonCorePacketLoweringV3,
}

impl HostedScalarObjectOwnerProfile {
	fn as_str(self) -> &'static str {
		match self {
			Self::NativeLoweringV1 => "hepta.hia.program.arm64-scalar-hia-lowering-object.v1",
			Self::NativeCoreLoweringV2 => "hepta.hia.program.arm64-scalar-hia-lowering-object.v2",
			Self::NativeJsonCorePacketLoweringV3 => {
				"hepta.hia.program.arm64-scalar-hia-lowering-object.v3"
			}
		}
	}
}

/// Optional finite supplied-object semantics, distinct from Core-only delivery.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum HostedScalarObjectProofProfile {
	#[serde(rename = "hepta.hia.arm64-scalar-supplied-object-semantics.v1")]
	SuppliedObjectSemanticsV1,
}

impl HostedScalarObjectProofProfile {
	fn as_str(self) -> &'static str {
		match self {
			Self::SuppliedObjectSemanticsV1 => {
				"hepta.hia.arm64-scalar-supplied-object-semantics.v1"
			}
		}
	}
}

/// Compile-only Typed workspace delivery, explicitly selected by the administrator.
/// This selection grants neither generated ELF execution nor a machine-code proof.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum TypedScalarWorkspaceProfile {
	#[serde(rename = "hepta.hia.agent.typed-scalar-workspace-elf.v1")]
	ThreeOwnerElfV1,
}

impl TypedScalarWorkspaceProfile {
	fn as_str(self) -> &'static str {
		match self {
			Self::ThreeOwnerElfV1 => "hepta.hia.agent.typed-scalar-workspace-elf.v1",
		}
	}
}

/// Complete pipeline object production from one exact source export.
/// This route does not select an installed Worker release or grant target execution.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum CompletePipelineSourceProfile {
	#[serde(rename = "hepta.hia.agent.complete-pipeline-source-object.v1")]
	SourceObjectV1,
}

impl CompletePipelineSourceProfile {
	fn as_str(self) -> &'static str {
		match self {
			Self::SourceObjectV1 => "hepta.hia.agent.complete-pipeline-source-object.v1",
		}
	}
}

/// Finite direct scalar-call execution selected only by an operator.
/// Each worker execution still requires its own fresh proof and loaded-byte checks.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum ScalarCallExecutionProfile {
	#[serde(rename = "scalar-call-loaded-execution-v1")]
	LoadedExecutionV1,
}

impl ScalarCallExecutionProfile {
	fn as_str(self) -> &'static str {
		match self {
			Self::LoadedExecutionV1 => "scalar-call-loaded-execution-v1",
		}
	}
}

/// Development-only v9 module producers selected by the administrator.
/// These routes retain the complete compiler subject and forbid target execution.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum SelfhostModuleProfile {
	#[serde(rename = "module-built-classic-v9-object-development-v1")]
	ClassicV9ObjectDevelopmentV1,
	#[serde(rename = "module-built-classic-v9-native-core-object-development-v1")]
	ClassicV9NativeCoreObjectDevelopmentV1,
	#[serde(rename = "module-built-classic-v9-generational-object-development-v1")]
	ClassicV9GenerationalObjectDevelopmentV1,
	#[serde(rename = "module-built-classic-v9-generational-native-core-object-development-v1")]
	ClassicV9GenerationalNativeCoreObjectDevelopmentV1,
	#[serde(
		rename = "module-built-classic-v9-generational-native-json-core-object-development-v1"
	)]
	ClassicV9GenerationalNativeJsonCoreObjectDevelopmentV1,
}

/// Build-source support only. This does not observe an installed Worker or target.
#[derive(Serialize)]
pub(crate) struct ModuleSourceCapability {
	profile: SelfhostModuleProfile,
	available_in_current_source_pair: bool,
	unavailable_reason: Option<&'static str>,
	installed_identity_verified: bool,
	target_probe_performed: bool,
}

pub(crate) type ModuleSourceCapabilities =
	[ModuleSourceCapability; SelfhostModuleProfile::ALL.len()];

impl SelfhostModuleProfile {
	pub(crate) const ALL: [Self; 5] = [
		Self::ClassicV9ObjectDevelopmentV1,
		Self::ClassicV9NativeCoreObjectDevelopmentV1,
		Self::ClassicV9GenerationalObjectDevelopmentV1,
		Self::ClassicV9GenerationalNativeCoreObjectDevelopmentV1,
		Self::ClassicV9GenerationalNativeJsonCoreObjectDevelopmentV1,
	];

	fn current_source_unavailability(self) -> Option<&'static str> {
		if hia_contract::C703_CONTRACT_SELECTED {
			return Some("current_v9_modules_not_in_c703_contract");
		}
		module_source_registry::unavailability(self)
	}

	pub(crate) fn source_capabilities() -> ModuleSourceCapabilities {
		Self::ALL.map(|profile| {
			let unavailable_reason = profile.current_source_unavailability();
			ModuleSourceCapability {
				profile,
				available_in_current_source_pair: unavailable_reason.is_none(),
				unavailable_reason,
				installed_identity_verified: false,
				target_probe_performed: false,
			}
		})
	}

	fn as_str(self) -> &'static str {
		match self {
			Self::ClassicV9ObjectDevelopmentV1 => "module-built-classic-v9-object-development-v1",
			Self::ClassicV9NativeCoreObjectDevelopmentV1 => {
				"module-built-classic-v9-native-core-object-development-v1"
			}
			Self::ClassicV9GenerationalObjectDevelopmentV1 => {
				"module-built-classic-v9-generational-object-development-v1"
			}
			Self::ClassicV9GenerationalNativeCoreObjectDevelopmentV1 => {
				"module-built-classic-v9-generational-native-core-object-development-v1"
			}
			Self::ClassicV9GenerationalNativeJsonCoreObjectDevelopmentV1 => {
				"module-built-classic-v9-generational-native-json-core-object-development-v1"
			}
		}
	}
}

/// Explicit hosted Linux deadline/progress selection, never a tool argument.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum EvaluationWindowProfile {
	#[serde(rename = "linux-original-owner-window-v1")]
	LinuxOriginalOwnerV1,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct HiaWorkerProfile {
	pub host: String,
	/// Omission keeps the prior profile bytes, argv and workload domain.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub evaluation_window_profile: Option<EvaluationWindowProfile>,
	/// Explicit ordinary Mac mode, compiler and SDK are operator-only and inseparable.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub execution_mode: Option<OrdinaryExecutionMode>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub macos_clang: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub macos_sdk: Option<String>,
	/// Fixed operator namespace and access; never selected by tool arguments.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub linux_owned: Option<LinuxOwnedOperator>,
	/// Operator-only immutable native Worker subject. Never a public tool input.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub worker_release_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub worker_release_sha256: Option<String>,
	/// Fixed private native lease helper; never selected by a tool caller.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub worker_release_ledger_config: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub worker_release_ledger_sha256: Option<String>,
	pub python_executable: String,
	/// Trusted installed Hepta source root. No caller-controlled PYTHONPATH is accepted.
	pub working_directory: String,
	/// Private store shared by this configured operator authority across sessions.
	pub state_root: String,
	#[serde(default)]
	pub artifact_roots: Vec<String>,
	/// Exact sorted source inventory returned by the installed worker's manifest command.
	pub worker_sha256: String,
	pub backend_sha256: String,
	pub catalog_sha256: String,
	/// Optional administrator-selected manifest for pinned native helper images.
	/// Omitted legacy fields must not change durable profile/request identities.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub native_helpers_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub native_helpers_sha256: Option<String>,
	/// Select an administrator-pinned producer, independently of native helpers.
	/// Explicit leaf delivery requires the leaf manifest; other profiles keep the compiler manifest.
	/// The digest pins the exact manifest bytes; the selected manifest pins its native image.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub selfhost_compiler_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub selfhost_compiler_sha256: Option<String>,
	/// Select the paired module manifest instead of the legacy compiler manifest.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub selfhost_module_profile: Option<SelfhostModuleProfile>,
	/// The Core composition owns this helper internally. This pin authenticates
	/// its report/proof identity; it never selects a separate helper CLI scope.
	/// Private M3 JSON owners are bound by the outer compiler manifest and backend
	/// identity. This field continues to name only the single-Core helper bundle.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub selfhost_module_native_helpers_sha256: Option<String>,
	/// Explicit finite shared delivery; absence preserves the canonical object producer.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub selfhost_delivery_profile: Option<String>,
	/// Execution is a separate administrator capability; omission preserves existing identities.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub selfhost_execution_profile: Option<String>,
	/// Explicit direct scalar-call execution, separate from every selfhost producer.
	/// None is omitted so existing durable request and profile identities are unchanged.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub scalar_call_execution_profile: Option<ScalarCallExecutionProfile>,
	/// The fixed graph/object/linker composition is seven fields, all present or all absent.
	/// Omitted fields preserve the old profile and durable request serialization.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub typed_scalar_workspace_profile: Option<TypedScalarWorkspaceProfile>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub typed_scalar_workspace_graph_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub typed_scalar_workspace_graph_manifest_sha256: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub typed_scalar_workspace_object_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub typed_scalar_workspace_object_manifest_sha256: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub typed_scalar_workspace_linker_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub typed_scalar_workspace_linker_manifest_sha256: Option<String>,
	/// Six fixed source-export fields form one selection. Omission preserves
	/// existing durable profile bytes and the installed/default worker launch.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub complete_pipeline_source_profile: Option<CompletePipelineSourceProfile>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub complete_pipeline_source_root: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub complete_pipeline_source_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub complete_pipeline_source_manifest_sha256: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub complete_pipeline_source_cold_report: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub complete_pipeline_source_cold_report_sha256: Option<String>,
	/// Hosted, object-only cross-target delivery. Absence preserves existing identities.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_profile: Option<HostedScalarObjectProfile>,
	/// Optional HIA native lowering/container pair; omitted fields preserve legacy selection shape.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_owner_profile: Option<HostedScalarObjectOwnerProfile>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_lowering_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_lowering_manifest_sha256: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_container_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_container_manifest_sha256: Option<String>,
	/// Core owner selected by v2/v3; absent for v1 and defaults.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_core_admission_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_core_admission_manifest_sha256: Option<String>,
	/// v3 selects all three additional pairs; absence preserves default/v1/v2 bytes.
	/// Raw artifact intake uses JSON owners; emission uses the admitted canonical
	/// Core with the packet owner. A selected identity is not an entry observation.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_json_decode_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_json_decode_manifest_sha256: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_json_canonical_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_json_canonical_manifest_sha256: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_packet_manifest: Option<String>,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_packet_manifest_sha256: Option<String>,
	/// Explicit object semantics checker; omitted profiles remain Core-only.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hosted_scalar_object_proof_profile: Option<HostedScalarObjectProofProfile>,
	#[serde(default = "default_timeout")]
	pub timeout_seconds: u64,
	#[serde(default = "default_memory")]
	pub memory_max_bytes: u64,
}

fn default_timeout() -> u64 {
	120
}
fn default_memory() -> u64 {
	1024 * 1024 * 1024
}

fn inside(path: &str, roots: &[String]) -> bool {
	roots.iter().any(|root| Path::new(path).starts_with(root))
}

fn profile_contract(profile: &HiaWorkerProfile) -> Result<ContractView> {
	if profile.execution_mode == Some(OrdinaryExecutionMode::LinuxOwnedNativeV1)
		|| profile.linux_owned.is_some()
	{
		linux_owned::contract(profile)
	} else {
		macos_scalar::contract(profile)
	}
}

pub(super) fn selected_contract(config: &RuntimeConfig) -> Result<ContractView> {
	config
		.hia_worker
		.as_ref()
		.map_or_else(|| Ok(ContractView::current()), profile_contract)
}

pub(super) fn validate_profile(config: &RuntimeConfig) -> Result<()> {
	let Some(profile) = &config.hia_worker else {
		return Ok(());
	};
	if !valid_name(&profile.host) {
		bail!("invalid HIA worker host alias");
	}
	let host = config.host(&profile.host)?;
	let contract = profile_contract(profile)?;
	if profile.evaluation_window_profile.is_some()
		&& (host.platform != Platform::Linux
			|| contract.is_macos_scalar()
			|| profile.execution_mode.is_some()
			|| profile.complete_pipeline_source_profile.is_some()
			|| profile.selfhost_execution_profile.is_some()
			|| profile.scalar_call_execution_profile.is_some()
			|| profile.worker_release_manifest.is_some()
			|| profile.worker_release_sha256.is_some())
	{
		bail!("evaluation window v1 requires explicit ordinary hosted Linux without selected execution or Worker release");
	}
	if contract.is_macos_scalar() {
		macos_scalar::validate_host(config, profile)?;
	}
	linux_owned::validate_host(config, profile)?;
	let release_selected =
		profile.worker_release_manifest.is_some() || profile.worker_release_sha256.is_some();
	// Old-owner observation does not require permission for a new execution.
	if (!contract.is_macos_scalar() && host.platform != Platform::Linux)
		|| (!release_selected && (!host.allow_execute || !host.allow_write))
	{
		bail!("HIA worker requires an executing, writable configured Linux host");
	}
	match (
		&profile.worker_release_manifest,
		&profile.worker_release_sha256,
	) {
		(None, None) => {}
		(Some(path), Some(digest)) => {
			if !super::rea_provider::is_sha256(digest)
				|| !super::rea_provider::absolute_normal_path(path)
				|| !inside(path, &host.allowed_read_path_prefixes)
				|| inside(path, &host.protected_path_prefixes)
				|| Path::new(path).starts_with(&profile.state_root)
			{
				bail!("Worker release selection requires a pinned immutable permitted manifest");
			}
			if host.execution_mode != super::runtime::config::ExecutionMode::Operator {
				bail!(
					"selected Worker image capture is unavailable in the isolated execution lane"
				);
			}
			let selected = serde_json::to_value(profile)?;
			if selected
				.as_object()
				.context("HIA profile is not an object")?
				.keys()
				.any(|key| key.starts_with("selfhost_") || key.starts_with("hosted_scalar_"))
			{
				bail!("native Worker release selection does not admit hosted or selfhost component overrides");
			}
			if selected
				.as_object()
				.context("HIA profile is not an object")?
				.keys()
				.any(|key| key.starts_with("typed_scalar_workspace_"))
			{
				bail!("native Worker release selection does not admit Typed workspace component overrides");
			}
		}
		_ => bail!("Worker release manifest and exact digest must be configured together"),
	}
	match (&profile.worker_release_ledger_config, &profile.worker_release_ledger_sha256) {
        (None,None) if !release_selected => {}
        (Some(path),Some(digest)) if release_selected => {
            if !super::rea_provider::is_sha256(digest)
                || !super::rea_provider::absolute_normal_path(path)
                || !inside(path,&host.allowed_read_path_prefixes)
                || inside(path,&host.protected_path_prefixes)
                || Path::new(path).starts_with(&profile.state_root) {
                bail!("selected Worker requires its pinned fixed private lease helper configuration");
            }
        }
        _ => bail!("Worker release and its complete private ledger helper selection must be configured together"),
    }
	if ![
		&profile.worker_sha256,
		&profile.backend_sha256,
		&profile.catalog_sha256,
	]
	.into_iter()
	.all(|digest| super::rea_provider::is_sha256(digest))
	{
		bail!("HIA worker requires exact lowercase SHA256 installation pins");
	}
	if profile.catalog_sha256 != contract.sha256() {
		bail!("HIA worker catalog differs from the runtime's registered tool contract");
	}
	// A separately built contract cannot advertise or admit the other branch's owners.
	// The build-selected catalog is fixed; omitted operator fields keep their old shape.
	if hia_contract::C703_CONTRACT_SELECTED
		&& (profile.hosted_scalar_object_profile.is_some()
			|| profile.hosted_scalar_object_owner_profile.is_some()
			|| profile.hosted_scalar_object_proof_profile.is_some()
			|| profile.selfhost_delivery_profile.as_deref() == Some(SELFHOST_SCALAR_LEAF_DELIVERY)
			|| profile.selfhost_execution_profile.as_deref()
				== Some(SELFHOST_SCALAR_LEAF_EXECUTION))
	{
		bail!("the c703-native-v1 build contract does not admit leaf or ARM operator profiles");
	}
	validate_module_selection(config, profile)?;
	validate_scalar_call_execution_selection(config, profile)?;
	validate_complete_pipeline_selection(config, profile)?;
	let typed_pairs = match (
		profile.typed_scalar_workspace_profile,
		profile.typed_scalar_workspace_graph_manifest.as_deref(),
		profile
			.typed_scalar_workspace_graph_manifest_sha256
			.as_deref(),
		profile.typed_scalar_workspace_object_manifest.as_deref(),
		profile
			.typed_scalar_workspace_object_manifest_sha256
			.as_deref(),
		profile.typed_scalar_workspace_linker_manifest.as_deref(),
		profile
			.typed_scalar_workspace_linker_manifest_sha256
			.as_deref(),
	) {
		(None, None, None, None, None, None, None) => Vec::new(),
		(
			Some(TypedScalarWorkspaceProfile::ThreeOwnerElfV1),
			Some(graph),
			Some(graph_sha),
			Some(object),
			Some(object_sha),
			Some(linker),
			Some(linker_sha),
		) => vec![
			(graph, graph_sha),
			(object, object_sha),
			(linker, linker_sha),
		],
		_ => bail!("HIA Typed workspace delivery requires all seven fixed administrator fields"),
	};
	if !typed_pairs.is_empty() {
		if hia_contract::C703_CONTRACT_SELECTED {
			bail!("the c703-native-v1 build contract does not admit Typed workspace operator profiles");
		}
		let selected = serde_json::to_value(profile)?;
		if release_selected
			|| profile.worker_release_ledger_config.is_some()
			|| profile.worker_release_ledger_sha256.is_some()
			|| selected
				.as_object()
				.context("HIA profile is not an object")?
				.keys()
				.any(|key| key.starts_with("hosted_scalar_"))
			|| profile.native_helpers_manifest.is_some()
			|| profile.native_helpers_sha256.is_some()
			|| profile.selfhost_compiler_manifest.is_some()
			|| profile.selfhost_compiler_sha256.is_some()
			|| profile.selfhost_delivery_profile.is_some()
			|| profile.selfhost_execution_profile.is_some()
		{
			bail!("HIA Typed workspace delivery excludes other helpers, producers, execution profiles and Worker releases");
		}
		let paths: BTreeSet<_> = typed_pairs.iter().map(|(path, _)| *path).collect();
		if paths.len() != 3 {
			bail!("HIA Typed workspace owners require three distinct manifest paths");
		}
		for (path, digest) in typed_pairs {
			if !super::rea_provider::is_sha256(digest)
				|| !super::rea_provider::absolute_normal_path(path)
				|| !inside(path, &host.allowed_read_path_prefixes)
				|| inside(path, &host.protected_path_prefixes)
				|| Path::new(path).starts_with(&profile.state_root)
			{
				bail!("HIA Typed workspace owners require exact manifest digests and permitted installation paths outside mutable state");
			}
		}
	}
	match (
		&profile.native_helpers_manifest,
		&profile.native_helpers_sha256,
	) {
		(None, None) => {}
		(Some(path), Some(digest)) => {
			if !super::rea_provider::is_sha256(digest)
				|| !super::rea_provider::absolute_normal_path(path)
				|| !inside(path, &host.allowed_read_path_prefixes)
				|| inside(path, &host.protected_path_prefixes)
				|| Path::new(path).starts_with(&profile.state_root)
			{
				bail!("HIA native helpers require an exact digest and permitted installation path outside mutable state");
			}
		}
		_ => bail!("HIA native helper manifest and digest must be configured together"),
	}
	match (
		&profile.selfhost_compiler_manifest,
		&profile.selfhost_compiler_sha256,
	) {
		(None, None) => {}
		(Some(path), Some(digest)) => {
			if !super::rea_provider::is_sha256(digest)
				|| !super::rea_provider::absolute_normal_path(path)
				|| !inside(path, &host.allowed_read_path_prefixes)
				|| inside(path, &host.protected_path_prefixes)
				|| Path::new(path).starts_with(&profile.state_root)
			{
				bail!("HIA selfhost compiler requires an exact manifest digest and permitted installation path outside mutable state");
			}
		}
		_ => bail!("HIA selfhost compiler manifest and digest must be configured together"),
	}
	if let Some(delivery) = &profile.selfhost_delivery_profile {
		if !matches!(
			delivery.as_str(),
			SELFHOST_SCALAR_SHARED_DELIVERY | SELFHOST_SCALAR_LEAF_DELIVERY
		) || profile.selfhost_compiler_manifest.is_none()
			|| profile.selfhost_compiler_sha256.is_none()
		{
			bail!(
				"HIA shared delivery requires the admitted scalar profile and paired compiler pins"
			);
		}
	}
	if let Some(execution) = &profile.selfhost_execution_profile {
		if !matches!(
			(
				profile.selfhost_delivery_profile.as_deref(),
				execution.as_str()
			),
			(
				Some(SELFHOST_SCALAR_SHARED_DELIVERY),
				SELFHOST_SCALAR_SHARED_EXECUTION
			) | (
				Some(SELFHOST_SCALAR_LEAF_DELIVERY),
				SELFHOST_SCALAR_LEAF_EXECUTION
			)
		) || profile.selfhost_compiler_manifest.is_none()
			|| profile.selfhost_compiler_sha256.is_none()
		{
			bail!("HIA scalar shared execution requires its explicit profile, shared delivery and paired compiler pins");
		}
	}
	if profile.hosted_scalar_object_profile.is_some()
		&& (profile.native_helpers_manifest.is_some()
			|| profile.native_helpers_sha256.is_some()
			|| profile.selfhost_compiler_manifest.is_some()
			|| profile.selfhost_compiler_sha256.is_some()
			|| profile.selfhost_delivery_profile.is_some()
			|| profile.selfhost_execution_profile.is_some())
	{
		bail!("HIA hosted scalar object delivery excludes selected native helpers and selfhost producers");
	}
	if profile.hosted_scalar_object_proof_profile.is_some()
		&& profile.hosted_scalar_object_profile.is_none()
	{
		bail!("HIA supplied ARM object proof requires an explicitly selected hosted scalar target");
	}
	let owner_pairs = match (
		profile.hosted_scalar_object_owner_profile,
		profile.hosted_scalar_object_lowering_manifest.as_deref(),
		profile
			.hosted_scalar_object_lowering_manifest_sha256
			.as_deref(),
		profile.hosted_scalar_object_container_manifest.as_deref(),
		profile
			.hosted_scalar_object_container_manifest_sha256
			.as_deref(),
		profile
			.hosted_scalar_object_core_admission_manifest
			.as_deref(),
		profile
			.hosted_scalar_object_core_admission_manifest_sha256
			.as_deref(),
		profile.hosted_scalar_object_json_decode_manifest.as_deref(),
		profile
			.hosted_scalar_object_json_decode_manifest_sha256
			.as_deref(),
		profile
			.hosted_scalar_object_json_canonical_manifest
			.as_deref(),
		profile
			.hosted_scalar_object_json_canonical_manifest_sha256
			.as_deref(),
		profile.hosted_scalar_object_packet_manifest.as_deref(),
		profile
			.hosted_scalar_object_packet_manifest_sha256
			.as_deref(),
	) {
		(None, None, None, None, None, None, None, None, None, None, None, None, None) => {
			Vec::new()
		}
		(
			Some(HostedScalarObjectOwnerProfile::NativeLoweringV1),
			Some(lowering),
			Some(lowering_sha),
			Some(container),
			Some(container_sha),
			None,
			None,
			None,
			None,
			None,
			None,
			None,
			None,
		) => vec![(lowering, lowering_sha), (container, container_sha)],
		(
			Some(HostedScalarObjectOwnerProfile::NativeCoreLoweringV2),
			Some(lowering),
			Some(lowering_sha),
			Some(container),
			Some(container_sha),
			Some(core),
			Some(core_sha),
			None,
			None,
			None,
			None,
			None,
			None,
		) => vec![
			(lowering, lowering_sha),
			(container, container_sha),
			(core, core_sha),
		],
		(
			Some(HostedScalarObjectOwnerProfile::NativeJsonCorePacketLoweringV3),
			Some(lowering),
			Some(lowering_sha),
			Some(container),
			Some(container_sha),
			Some(core),
			Some(core_sha),
			Some(decode),
			Some(decode_sha),
			Some(canonical),
			Some(canonical_sha),
			Some(packet),
			Some(packet_sha),
		) => vec![
			(lowering, lowering_sha),
			(container, container_sha),
			(core, core_sha),
			(decode, decode_sha),
			(canonical, canonical_sha),
			(packet, packet_sha),
		],
		_ => bail!(
			"HIA native ARM owners require their complete version-specific manifest selection"
		),
	};
	if !owner_pairs.is_empty() {
		if profile.hosted_scalar_object_profile.is_none() {
			bail!("HIA native ARM owners require an explicitly selected hosted scalar target");
		}
		for (path, digest) in owner_pairs {
			if !super::rea_provider::is_sha256(digest)
				|| !super::rea_provider::absolute_normal_path(path)
				|| !inside(path, &host.allowed_read_path_prefixes)
				|| inside(path, &host.protected_path_prefixes)
				|| Path::new(path).starts_with(&profile.state_root)
			{
				bail!("HIA native ARM owners require exact manifest digests and permitted installation paths outside mutable state");
			}
		}
	}
	if !(1..=3600).contains(&profile.timeout_seconds)
		|| !(64 * 1024 * 1024..=16 * 1024 * 1024 * 1024).contains(&profile.memory_max_bytes)
		|| profile.artifact_roots.len() > 32
	{
		bail!("HIA worker resource limits exceed the admitted profile bounds");
	}
	for path in [
		&profile.python_executable,
		&profile.working_directory,
		&profile.state_root,
	]
	.into_iter()
	.chain(&profile.artifact_roots)
	{
		if !super::rea_provider::absolute_normal_path(path)
			|| !inside(path, &host.allowed_read_path_prefixes)
			|| inside(path, &host.protected_path_prefixes)
		{
			bail!("HIA profile path exceeds the configured host read policy");
		}
	}
	if profile.state_root == "/"
		|| !inside(&profile.state_root, &host.allowed_write_path_prefixes)
		|| Path::new(&profile.working_directory).starts_with(&profile.state_root)
		|| Path::new(&profile.state_root).starts_with(&profile.working_directory)
	{
		bail!("HIA state requires a writable private root disjoint from the installed source");
	}
	if !host.allowed_cwd_prefixes.is_empty()
		&& !inside(&profile.working_directory, &host.allowed_cwd_prefixes)
	{
		bail!("HIA installation exceeds its host execution roots");
	}
	Ok(())
}

/// Resolve the internal Core helper and the legacy helper as distinct selections.
/// A module helper pin is never an independent native-helper authority.
fn selected_native_helpers_sha256(profile: &HiaWorkerProfile) -> Result<Option<&str>> {
	let external =
		profile.native_helpers_manifest.is_some() || profile.native_helpers_sha256.is_some();
	match (
		profile.selfhost_module_profile,
		profile.selfhost_module_native_helpers_sha256.as_deref(),
	) {
		(None, None) => Ok(profile.native_helpers_sha256.as_deref()),
		(
			Some(
				SelfhostModuleProfile::ClassicV9ObjectDevelopmentV1
				| SelfhostModuleProfile::ClassicV9GenerationalObjectDevelopmentV1,
			),
			None,
		) if !external => Ok(None),
		(
			Some(
				SelfhostModuleProfile::ClassicV9NativeCoreObjectDevelopmentV1
				| SelfhostModuleProfile::ClassicV9GenerationalNativeCoreObjectDevelopmentV1
				| SelfhostModuleProfile::ClassicV9GenerationalNativeJsonCoreObjectDevelopmentV1,
			),
			Some(digest),
		) if !external && super::rea_provider::is_sha256(digest) => Ok(Some(digest)),
		_ => bail!("HIA module Core helper identity requires exactly its paired module profile without an external helper selection"),
	}
}

/// Only the finite explicit development module routes may use the paired manifest.
/// Manifest path/hash admission remains the ordinary selfhost compiler boundary.
fn validate_module_selection(config: &RuntimeConfig, profile: &HiaWorkerProfile) -> Result<()> {
	selected_native_helpers_sha256(profile)?;
	if profile.selfhost_module_profile.is_none() {
		return Ok(());
	}
	if hia_contract::C703_CONTRACT_SELECTED {
		bail!("the c703-native-v1 build contract does not admit v9 module operator profiles");
	}
	if let Some(reason) = profile
		.selfhost_module_profile
		.and_then(SelfhostModuleProfile::current_source_unavailability)
	{
		bail!("HIA module profile is unavailable in the current source pair: {reason}");
	}
	if config.host(&profile.host)?.execution_mode != super::runtime::config::ExecutionMode::Operator
	{
		bail!("HIA module compilation requires an explicit operator host");
	}
	if profile.selfhost_compiler_manifest.is_none() || profile.selfhost_compiler_sha256.is_none() {
		bail!("HIA module compilation requires both administrator manifest pins");
	}
	let selected = serde_json::to_value(profile)?;
	if profile.selfhost_delivery_profile.is_some()
		|| profile.selfhost_execution_profile.is_some()
		|| profile.scalar_call_execution_profile.is_some()
		|| selected
			.as_object()
			.context("HIA profile is not an object")?
			.keys()
			.any(|name| {
				[
					"worker_release_",
					"native_helpers_",
					"hosted_scalar_",
					"typed_scalar_workspace_",
					"complete_pipeline_source_",
				]
				.iter()
				.any(|prefix| name.starts_with(prefix))
			}) {
		bail!("HIA module compilation excludes other helpers, producers, delivery, execution and Worker releases");
	}
	Ok(())
}

/// Direct execution requires an explicit exclusive operator selection. The
/// worker separately binds its source and repeats every proof before loading.
fn validate_scalar_call_execution_selection(
	config: &RuntimeConfig,
	profile: &HiaWorkerProfile,
) -> Result<()> {
	if profile.scalar_call_execution_profile.is_none() {
		return Ok(());
	}
	if hia_contract::C703_CONTRACT_SELECTED {
		bail!("the c703-native-v1 build contract does not admit scalar-call execution profiles");
	}
	if config.host(&profile.host)?.execution_mode != super::runtime::config::ExecutionMode::Operator
	{
		bail!("HIA scalar-call execution requires an explicit operator host");
	}
	// Reject even a partial or empty other selection. Never erase an inherited
	// helper environment or native scope to make this direct producer admissible.
	let selected = serde_json::to_value(profile)?;
	if selected
		.as_object()
		.context("HIA profile is not an object")?
		.keys()
		.any(|name| {
			[
				"worker_release_",
				"native_helpers_",
				"selfhost_",
				"hosted_scalar_",
				"typed_scalar_workspace_",
				"complete_pipeline_source_",
			]
			.iter()
			.any(|prefix| name.starts_with(prefix))
		}) {
		bail!("HIA scalar-call execution excludes other helpers, producers and Worker releases");
	}
	Ok(())
}

/// All source and executable paths remain administrator-owned. The source
/// Worker independently checks canonical non-symlink originals and cold/source
/// correspondence; controller policy admission is not that qualification.
fn validate_complete_pipeline_selection(
	config: &RuntimeConfig,
	profile: &HiaWorkerProfile,
) -> Result<()> {
	let (root, manifest, manifest_sha, cold, cold_sha) = match (
		profile.complete_pipeline_source_profile,
		profile.complete_pipeline_source_root.as_deref(),
		profile.complete_pipeline_source_manifest.as_deref(),
		profile.complete_pipeline_source_manifest_sha256.as_deref(),
		profile.complete_pipeline_source_cold_report.as_deref(),
		profile
			.complete_pipeline_source_cold_report_sha256
			.as_deref(),
	) {
		(None, None, None, None, None, None) => return Ok(()),
		(
			Some(CompletePipelineSourceProfile::SourceObjectV1),
			Some(root),
			Some(manifest),
			Some(manifest_sha),
			Some(cold),
			Some(cold_sha),
		) => (root, manifest, manifest_sha, cold, cold_sha),
		_ => bail!(
			"HIA complete pipeline source delivery requires all six fixed administrator fields"
		),
	};
	if hia_contract::C703_CONTRACT_SELECTED {
		bail!("the c703-native-v1 build contract does not admit complete pipeline source profiles");
	}
	let selected = serde_json::to_value(profile)?;
	if selected
		.as_object()
		.context("HIA profile is not an object")?
		.keys()
		.any(|key| {
			[
				"worker_release_",
				"native_helpers_",
				"selfhost_",
				"hosted_scalar_",
				"typed_scalar_workspace_",
			]
			.iter()
			.any(|prefix| key.starts_with(*prefix))
		}) {
		bail!("HIA complete pipeline source delivery excludes other helpers, producers, execution profiles and Worker releases");
	}
	if root != profile.working_directory
		|| manifest == cold
		|| !super::rea_provider::is_sha256(manifest_sha)
		|| !super::rea_provider::is_sha256(cold_sha)
	{
		bail!("HIA complete pipeline source delivery requires its exact worker root and distinct independently pinned originals");
	}
	let launcher = format!("{root}/tools/run_hia_complete_pipeline_source_worker.py");
	// The selected host is Linux; do not join its path with controller OS separators.
	let (directory, _) = manifest
		.rsplit_once('/')
		.context("HIA complete pipeline manifest has no installation directory")?;
	let compiler = format!("{directory}/hia-workspace-compile");
	let host = config.host(&profile.host)?;
	for path in [root, launcher.as_str(), manifest, cold, compiler.as_str()] {
		if !super::rea_provider::absolute_normal_path(path)
			|| !inside(path, &host.allowed_read_path_prefixes)
			|| inside(path, &host.protected_path_prefixes)
			|| Path::new(path).starts_with(&profile.state_root)
		{
			bail!("HIA complete pipeline source inputs and fixed executables require permitted installation paths outside mutable state");
		}
	}
	Ok(())
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct WorkerRequest {
	schema: String,
	tool: String,
	arguments: Value,
	request_sha256: String,
	profile_sha256: String,
	catalog_sha256: String,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct WorkerReport {
	schema: String,
	tool: String,
	request_sha256: String,
	profile_sha256: String,
	catalog_sha256: String,
	worker_sha256: String,
	backend_sha256: String,
	#[serde(default)]
	native_helpers_sha256: Option<String>,
	complete: bool,
	response: Value,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct PreparedRequest {
	pub(crate) params: ProcessStartParams,
	worker: WorkerRequest,
	pub(crate) profile: HiaWorkerProfile,
}

/// Sort every object, independently of serde_json's optional map-order feature.
pub(crate) fn canonical(value: &Value) -> Result<Vec<u8>> {
	fn write(value: &Value, out: &mut Vec<u8>) -> Result<()> {
		match value {
			Value::Object(object) => {
				out.push(b'{');
				let mut items: Vec<_> = object.iter().collect();
				items.sort_by_key(|(left, _)| *left);
				for (index, (key, value)) in items.into_iter().enumerate() {
					if index != 0 {
						out.push(b',');
					}
					serde_json::to_writer(&mut *out, key)?;
					out.push(b':');
					write(value, out)?;
				}
				out.push(b'}');
			}
			Value::Array(array) => {
				out.push(b'[');
				for (index, value) in array.iter().enumerate() {
					if index != 0 {
						out.push(b',');
					}
					write(value, out)?;
				}
				out.push(b']');
			}
			_ => serde_json::to_writer(out, value)?,
		}
		Ok(())
	}
	let mut out = Vec::new();
	write(value, &mut out)?;
	Ok(out)
}

fn normalize_capture_path(
	arguments: &mut Value,
	workdir: &Path,
	profile: &HiaWorkerProfile,
	config: &RuntimeConfig,
) -> Result<()> {
	if arguments["source"]["kind"] != "path" {
		return Ok(());
	}
	let selected = capture_path_identity(arguments, workdir, profile, config)?;
	let host = config.host(&profile.host)?;
	if !inside(&selected, &host.allowed_read_path_prefixes)
		|| inside(&selected, &host.protected_path_prefixes)
	{
		bail!("HIA capture path is outside its fixed worker and artifact policy");
	}
	arguments["source"]["path"] = json!(selected);
	Ok(())
}

/// Resolve only the original caller spelling; this opens no path. Current
/// admission separately checks today's read policy before any capture effect.
fn capture_path_identity(
	arguments: &Value,
	workdir: &Path,
	profile: &HiaWorkerProfile,
	config: &RuntimeConfig,
) -> Result<String> {
	let path = arguments["source"]["path"]
		.as_str()
		.context("artifact path missing")?;
	let resolved = super::fs::remote::resolve_path_source(path, workdir);
	let (alias, selected, user_explicit, port_explicit) = match resolved {
		super::fs::PathSource::Remote {
			host,
			path,
			user_explicit,
			port_explicit,
			..
		} => (host, path, user_explicit, port_explicit),
		super::fs::PathSource::Local(path) => {
			// Bare absolute paths are on the configured worker host. A relative
			// controller workdir must never silently select a different machine.
			if !arguments["source"]["path"]
				.as_str()
				.is_some_and(|path| path.starts_with('/'))
			{
				bail!("HIA capture requires an absolute worker path or its registered SSH URI");
			}
			(
				profile.host.clone(),
				path.to_str()
					.context("HIA capture path is not UTF-8")?
					.to_owned(),
				false,
				false,
			)
		}
	};
	let (name, _) = config
		.host_by_alias(&alias)
		.context("HIA capture host is not configured")?;
	if name != profile.host
		|| user_explicit
		|| port_explicit
		|| !super::rea_provider::absolute_normal_path(&selected)
		|| !inside(&selected, &profile.artifact_roots)
	{
		bail!("HIA capture path is outside its fixed worker and artifact policy");
	}
	Ok(selected)
}

/// A request outside the selected Typed workspace's finite scope.
#[derive(Debug)]
struct TypedWorkspaceScopeError(&'static str);

impl std::fmt::Display for TypedWorkspaceScopeError {
	fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
		formatter.write_str(self.0)
	}
}

impl std::error::Error for TypedWorkspaceScopeError {}

fn typed_workspace_import(arguments: &Value) -> bool {
	arguments["change"]["kind"] == "import"
		&& matches!(
			arguments["change"]["format"].as_str(),
			Some("core-workspace-json.v1" | "module-workspace-json.v1")
		)
}

/// Reject known out-of-scope Typed operations before constructing a worker
/// request or durable owner. The other build/profile paths retain their admission.
fn validate_typed_request_scope(
	tool: &str,
	arguments: &Value,
	profile: &HiaWorkerProfile,
) -> Result<()> {
	if profile.typed_scalar_workspace_profile.is_none() {
		return Ok(());
	}
	match tool {
		"hia_slot_status" => {
			bail!(TypedWorkspaceScopeError(
				"HIA Typed workspace request does not admit slot observation"
			));
		}
		"hia_evaluate" | "hia_adopt" | "hia_rollback" => {
			bail!(TypedWorkspaceScopeError(
				"HIA Typed workspace request does not admit execution or activation"
			));
		}
		"hia_candidate" if !typed_workspace_import(arguments) => {
			bail!(TypedWorkspaceScopeError(
				"HIA Typed workspace request requires a canonical workspace import"
			));
		}
		"hia_verify"
			if arguments["subject"] != json!({"kind":"core"})
				|| arguments["claims"] != json!(["core_admission"])
				|| !arguments["base_program"].is_null() =>
		{
			bail!(TypedWorkspaceScopeError("HIA Typed workspace request admits only Core admission without base or machine claims"));
		}
		"hia_emit"
			if arguments["output_kind"] != "executable"
				|| arguments["codegen"]["kind"] != "canonical"
				|| arguments["verification_receipts"]
					.as_array()
					.is_none_or(|receipts| receipts.is_empty()) =>
		{
			bail!(TypedWorkspaceScopeError("HIA Typed workspace request requires canonical executable emission with verification receipts"));
		}
		_ => {}
	}
	Ok(())
}

/// Scope failures retain their identity through diagnostic context.
#[derive(Debug)]
struct CompletePipelineScopeError(&'static str);

impl std::fmt::Display for CompletePipelineScopeError {
	fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
		formatter.write_str(self.0)
	}
}

impl std::error::Error for CompletePipelineScopeError {}

/// Reject visible unsupported operations before reserving an original process
/// owner. The Worker still validates artifact contents and original receipts.
fn validate_complete_pipeline_request_scope(
	tool: &str,
	arguments: &Value,
	profile: &HiaWorkerProfile,
) -> Result<()> {
	if profile.complete_pipeline_source_profile.is_none() {
		return Ok(());
	}
	match tool {
		"hia_slot_status" | "hia_evaluate" | "hia_adopt" | "hia_rollback" => {
			bail!(CompletePipelineScopeError(
				"HIA complete pipeline source request does not admit execution, activation or slots"
			));
		}
		"hia_context" if !arguments["baseline_program"].is_null() => {
			bail!(CompletePipelineScopeError(
				"HIA complete pipeline source request requires a compile-only context without a baseline"
			));
		}
		"hia_inspect" if arguments["view"] == "lowering" => {
			bail!(CompletePipelineScopeError(
				"HIA complete pipeline source request does not admit direct-emitter lowering inspection"
			));
		}
		"hia_candidate"
			if arguments["change"]["kind"] != "import"
				|| arguments["change"]["format"] != "core-json" =>
		{
			bail!(CompletePipelineScopeError(
				"HIA complete pipeline source request requires explicit primitive-v8 Core JSON import"
			));
		}
		"hia_verify"
			if arguments["subject"] != json!({"kind":"core"})
				|| arguments["claims"] != json!(["core_admission"])
				|| !arguments["base_program"].is_null() =>
		{
			bail!(CompletePipelineScopeError(
				"HIA complete pipeline source request admits only Core admission without base or machine claims"
			));
		}
		"hia_emit"
			if arguments["output_kind"] != "object"
				|| arguments["codegen"]["kind"] != "canonical"
				|| arguments["verification_receipts"]
					.as_array()
					.is_none_or(|receipts| receipts.is_empty()) =>
		{
			bail!(CompletePipelineScopeError(
				"HIA complete pipeline source request requires canonical object emission with verification receipts"
			));
		}
		_ => {}
	}
	Ok(())
}

pub(super) fn prepare_request(
	config: &RuntimeConfig,
	tool: &str,
	mut arguments: Value,
	workdir: &Path,
) -> Result<PreparedRequest> {
	validate_profile(config)?;
	if let Some(profile) = &config.hia_worker {
		let host = config.host(&profile.host)?;
		if !host.allow_execute || !host.allow_write {
			bail!("new HIA admission requires execution and write permissions");
		}
	}
	selected_contract(config)?.validate_input(tool, &arguments)?;
	let transport_arguments_sha256 = sha256(&canonical(&arguments)?);
	let profile = config
		.hia_worker
		.as_ref()
		.context("HIA tools are disabled; configure a pinned HIA worker")?
		.clone();
	if tool != "hia_describe"
		&& tool != "hia_resource_read"
		&& arguments["catalog_sha256"] != profile.catalog_sha256
	{
		bail!("HIA catalog changed; discover the current contract before creating a request");
	}
	if profile_contract(&profile)?.is_macos_scalar() {
		macos_scalar::validate_input(tool, &arguments, &profile)?;
	}
	linux_owned::validate_input(tool, &arguments, &profile)?;
	validate_typed_request_scope(tool, &arguments, &profile)?;
	validate_complete_pipeline_request_scope(tool, &arguments, &profile)?;
	if tool == "hia_artifact" {
		normalize_capture_path(&mut arguments, workdir, &profile, config)?;
	}
	let profile_sha256 = sha256(&canonical(&serde_json::to_value(&profile)?)?);
	let body = json!({
		"schema":"hia-agent-worker-request-v1", "tool":tool, "arguments":arguments,
		"profile_sha256":profile_sha256, "catalog_sha256":profile.catalog_sha256,
	});
	let request_sha256 = sha256(&canonical(&body)?);
	let worker = WorkerRequest {
		schema: "hia-agent-worker-request-v1".into(),
		tool: tool.into(),
		arguments,
		request_sha256: request_sha256.clone(),
		profile_sha256,
		catalog_sha256: profile.catalog_sha256.clone(),
	};
	// Payload and profile are deliberately absent for keyed requests: an altered
	// request with the same tool/key must collide in the durable owner. Explicit
	// discovery and slot observation keys select fresh observations, not new authority.
	let identity = match explicit_request_key(tool, &worker.arguments) {
		Some(key) => json!({"tool":tool,"key":key}),
		None => json!({"tool":tool,"readonly_request_sha256":request_sha256}),
	};
	let key = format!("hia-agent-{}", sha256(&canonical(&identity)?));
	let params = process_params(&profile, &worker, &transport_arguments_sha256, &key)?;
	Ok(PreparedRequest {
		params,
		worker,
		profile,
	})
}

fn process_params(
	profile: &HiaWorkerProfile,
	worker: &WorkerRequest,
	transport_arguments_sha256: &str,
	key: &str,
) -> Result<ProcessStartParams> {
	let contract = profile_contract(profile)?;
	let mut args = if profile.complete_pipeline_source_profile.is_some() {
		let root = profile
			.complete_pipeline_source_root
			.as_deref()
			.context("HIA complete pipeline source root is missing")?;
		vec![
			"-I".into(),
			"-B".into(),
			format!("{root}/tools/run_hia_complete_pipeline_source_worker.py"),
		]
	} else {
		vec![
			"-B".into(),
			"-E".into(),
			"-s".into(),
			"-m".into(),
			"hepta.hia_agent_worker".into(),
		]
	};
	args.extend([
		"--state-root".into(),
		profile.state_root.clone(),
		"--expected-worker-sha256".into(),
		profile.worker_sha256.clone(),
		"--expected-backend-sha256".into(),
		profile.backend_sha256.clone(),
		"--expected-catalog-sha256".into(),
		profile.catalog_sha256.clone(),
	]);
	if let Some(source) = profile.complete_pipeline_source_profile {
		args.extend([
			"--complete-pipeline-source-profile".into(),
			source.as_str().into(),
		]);
		for (flag, value) in [
			("root", &profile.complete_pipeline_source_root),
			("manifest", &profile.complete_pipeline_source_manifest),
			(
				"manifest-sha256",
				&profile.complete_pipeline_source_manifest_sha256,
			),
			("cold-report", &profile.complete_pipeline_source_cold_report),
			(
				"cold-report-sha256",
				&profile.complete_pipeline_source_cold_report_sha256,
			),
		] {
			args.extend([
				format!("--complete-pipeline-source-{flag}"),
				value
					.as_ref()
					.context("HIA complete pipeline source selection is incomplete")?
					.clone(),
			]);
		}
	}
	for root in &profile.artifact_roots {
		args.extend(["--artifact-root".into(), root.clone()]);
	}
	if let (Some(manifest), Some(digest)) = (
		&profile.native_helpers_manifest,
		&profile.native_helpers_sha256,
	) {
		args.extend([
			"--native-helpers-manifest".into(),
			manifest.clone(),
			"--expected-native-helpers-sha256".into(),
			digest.clone(),
		]);
	}
	if let (Some(manifest), Some(digest)) = (
		&profile.selfhost_compiler_manifest,
		&profile.selfhost_compiler_sha256,
	) {
		args.extend([
			"--selfhost-compiler-manifest".into(),
			manifest.clone(),
			"--selfhost-compiler-sha256".into(),
			digest.clone(),
		]);
	}
	if let Some(module) = profile.selfhost_module_profile {
		args.extend(["--selfhost-module-profile".into(), module.as_str().into()]);
	}
	if let Some(delivery) = &profile.selfhost_delivery_profile {
		args.extend(["--selfhost-delivery-profile".into(), delivery.clone()]);
	}
	if let Some(execution) = &profile.selfhost_execution_profile {
		args.extend(["--selfhost-execution-profile".into(), execution.clone()]);
	}
	if let Some(execution) = profile.scalar_call_execution_profile {
		args.extend([
			"--scalar-call-execution-profile".into(),
			execution.as_str().into(),
		]);
	}
	if let Some(hosted) = profile.hosted_scalar_object_profile {
		args.extend([
			"--hosted-scalar-object-profile".into(),
			hosted.as_str().into(),
		]);
	}
	if let Some(proof) = profile.hosted_scalar_object_proof_profile {
		args.extend([
			"--hosted-scalar-object-proof-profile".into(),
			proof.as_str().into(),
		]);
	}
	if let (Some(owner), Some(lowering), Some(lowering_sha), Some(container), Some(container_sha)) = (
		profile.hosted_scalar_object_owner_profile,
		&profile.hosted_scalar_object_lowering_manifest,
		&profile.hosted_scalar_object_lowering_manifest_sha256,
		&profile.hosted_scalar_object_container_manifest,
		&profile.hosted_scalar_object_container_manifest_sha256,
	) {
		args.extend([
			"--hosted-scalar-object-owner-profile".into(),
			owner.as_str().into(),
			"--hosted-scalar-object-lowering-manifest".into(),
			lowering.clone(),
			"--hosted-scalar-object-lowering-manifest-sha256".into(),
			lowering_sha.clone(),
			"--hosted-scalar-object-container-manifest".into(),
			container.clone(),
			"--hosted-scalar-object-container-manifest-sha256".into(),
			container_sha.clone(),
		]);
	}
	if let (Some(manifest), Some(digest)) = (
		&profile.hosted_scalar_object_core_admission_manifest,
		&profile.hosted_scalar_object_core_admission_manifest_sha256,
	) {
		args.extend([
			"--hosted-scalar-object-core-admission-manifest".into(),
			manifest.clone(),
			"--hosted-scalar-object-core-admission-manifest-sha256".into(),
			digest.clone(),
		]);
	}
	for (flag, manifest, digest) in [
		(
			"hosted-scalar-object-json-decode-manifest",
			&profile.hosted_scalar_object_json_decode_manifest,
			&profile.hosted_scalar_object_json_decode_manifest_sha256,
		),
		(
			"hosted-scalar-object-json-canonical-manifest",
			&profile.hosted_scalar_object_json_canonical_manifest,
			&profile.hosted_scalar_object_json_canonical_manifest_sha256,
		),
		(
			"hosted-scalar-object-packet-manifest",
			&profile.hosted_scalar_object_packet_manifest,
			&profile.hosted_scalar_object_packet_manifest_sha256,
		),
	] {
		if let (Some(manifest), Some(digest)) = (manifest, digest) {
			args.extend([
				format!("--{flag}"),
				manifest.clone(),
				format!("--{flag}-sha256"),
				digest.clone(),
			]);
		}
	}
	if let Some(typed) = profile.typed_scalar_workspace_profile {
		args.extend([
			"--typed-scalar-workspace-profile".into(),
			typed.as_str().into(),
		]);
	}
	for (flag, manifest, digest) in [
		(
			"typed-scalar-workspace-graph-manifest",
			&profile.typed_scalar_workspace_graph_manifest,
			&profile.typed_scalar_workspace_graph_manifest_sha256,
		),
		(
			"typed-scalar-workspace-object-manifest",
			&profile.typed_scalar_workspace_object_manifest,
			&profile.typed_scalar_workspace_object_manifest_sha256,
		),
		(
			"typed-scalar-workspace-linker-manifest",
			&profile.typed_scalar_workspace_linker_manifest,
			&profile.typed_scalar_workspace_linker_manifest_sha256,
		),
	] {
		if let (Some(manifest), Some(digest)) = (manifest, digest) {
			args.extend([
				format!("--{flag}"),
				manifest.clone(),
				format!("--{flag}-sha256"),
				digest.clone(),
			]);
		}
	}
	if profile.execution_mode == Some(OrdinaryExecutionMode::LinuxOwnedNativeV1) {
		linux_owned::append_arguments(profile, &mut args)?;
	} else if let Some(mode) = profile.execution_mode {
		args.extend([
			"--execution-mode".into(),
			mode.as_str().into(),
			"--macos-clang".into(),
			profile
				.macos_clang
				.as_ref()
				.context("ordinary Mac compiler is missing")?
				.clone(),
			"--macos-sdk".into(),
			profile
				.macos_sdk
				.as_ref()
				.context("ordinary Mac SDK is missing")?
				.clone(),
		]);
	}
	// Explicit operator selection; absence preserves the old input domain.
	if worker.tool == "hia_evaluate" && profile.evaluation_window_profile.is_some() {
		args.push("--hia-evaluate-window-v1".into());
	}
	args.push("--request-json-stdin".into());
	let mut stdin = String::from_utf8(canonical(&serde_json::to_value(worker)?)?)?;
	stdin.push('\n');
	if stdin.len() > MAX_WORKER_BYTES {
		bail!("HIA worker request exceeds 512 KiB");
	}
	Ok(ProcessStartParams {
		host: profile.host.clone(),
		executable: profile.python_executable.clone(),
		args,
		cwd: Some(profile.working_directory.clone()),
		env: BTreeMap::from([
			("LC_ALL".into(), "C.UTF-8".into()),
			// Preserve the original caller spelling even when path resolution
			// normalizes a registered SSH URI before sending it to the worker.
			(
				"HIA_TRANSPORT_ARGUMENTS_SHA256".into(),
				transport_arguments_sha256.to_owned(),
			),
		]),
		stdin: Some(stdin),
		timeout_seconds: Some(profile.timeout_seconds),
		idempotency_key: Some(key.to_owned()),
		nice: Some(0),
		// Mac's declared guardian retains its native wall/CPU/stack bounds.
		// A detached Mac Worker does not acquire Linux cgroup guarantees.
		cpu_quota_percent: (!contract.is_macos_scalar()).then_some(100),
		memory_max_bytes: (!contract.is_macos_scalar()).then_some(profile.memory_max_bytes),
	})
}

// The observation key shares the existing durable owner protocol. Payload and
// profile remain outside the owner key so an altered retry cannot select a new job.
fn explicit_request_key<'a>(tool: &str, arguments: &'a Value) -> Option<&'a str> {
	let field = if tool == "hia_describe" && !hia_contract::C703_CONTRACT_SELECTED {
		"observation_key"
	} else {
		"request_key"
	};
	arguments.get(field).and_then(Value::as_str)
}

pub(crate) fn mutation_owner_key(tool: &str, arguments: &Value) -> Result<Option<String>> {
	explicit_request_key(tool, arguments)
		.map(|key| {
			Ok(format!(
				"hia-agent-{}",
				sha256(&canonical(&json!({"tool":tool,"key":key}))?)
			))
		})
		.transpose()
}

impl PreparedRequest {
	pub(crate) fn validate_frozen(&self, tool: &str, original: &Value) -> Result<()> {
		self.validate_frozen_with_contract(tool, original, profile_contract(&self.profile)?)
	}

	pub(crate) fn validate_frozen_with_contract(
		&self,
		tool: &str,
		original: &Value,
		contract: ContractView,
	) -> Result<()> {
		contract.validate_input(tool, original)?;
		contract.validate_input(tool, &self.worker.arguments)?;
		validate_retained_native_profile_scope(contract, &self.profile)?;
		if !contract.permits_scalar_call_profiles()
			&& self.profile.scalar_call_execution_profile.is_some()
		{
			bail!("historical HIA owner introduced a scalar-call execution profile absent from its reviewed catalogue");
		}
		if !contract.permits_complete_pipeline_profiles()
			&& serde_json::to_value(&self.profile)?
				.as_object()
				.context("frozen HIA profile is not an object")?
				.keys()
				.any(|name| name.starts_with("complete_pipeline_source_"))
		{
			bail!("historical HIA owner introduced a complete pipeline source profile absent from its reviewed catalogue");
		}
		if !contract.permits_typed_workspace_profiles()
			&& serde_json::to_value(&self.profile)?
				.as_object()
				.context("frozen HIA profile is not an object")?
				.keys()
				.any(|name| name.starts_with("typed_scalar_workspace_"))
		{
			bail!("historical HIA owner introduced a profile absent from its reviewed catalogue");
		}
		if self.worker.schema != "hia-agent-worker-request-v1"
			|| self.worker.tool != tool
			|| self.worker.catalog_sha256 != self.profile.catalog_sha256
			|| self.profile.catalog_sha256 != contract.sha256()
			|| self.worker.profile_sha256
				!= sha256(&canonical(&serde_json::to_value(&self.profile)?)?)
		{
			bail!("frozen HIA request profile or tool differs");
		}
		let body = json!({"schema":self.worker.schema,"tool":tool,"arguments":self.worker.arguments,
            "profile_sha256":self.worker.profile_sha256,"catalog_sha256":self.worker.catalog_sha256});
		if self.worker.request_sha256 != sha256(&canonical(&body)?) {
			bail!("frozen HIA request digest differs");
		}
		let mut caller = original.clone();
		let mut worker_arguments = self.worker.arguments.clone();
		if tool == "hia_artifact"
			&& caller["source"]["kind"] == "path"
			&& worker_arguments["source"]["kind"] == "path"
		{
			// The admitted path was resolved once. Observation never resolves
			// or reopens the current caller's path.
			caller["source"]["path"] = Value::Null;
			worker_arguments["source"]["path"] = Value::Null;
		}
		if canonical(&caller)? != canonical(&worker_arguments)? {
			bail!("frozen HIA worker body differs from original transport arguments");
		}
		let identity = match explicit_request_key(tool, &self.worker.arguments) {
			Some(key) => json!({"tool":tool,"key":key}),
			None => json!({"tool":tool,"readonly_request_sha256":self.worker.request_sha256}),
		};
		let key = format!("hia-agent-{}", sha256(&canonical(&identity)?));
		let expected = process_params(
			&self.profile,
			&self.worker,
			&sha256(&canonical(original)?),
			&key,
		)?;
		if canonical(&serde_json::to_value(&expected)?)?
			!= canonical(&serde_json::to_value(&self.params)?)?
		{
			bail!("frozen HIA process differs from its complete original request");
		}
		Ok(())
	}

	fn require_observation_contract(&self, contract: ContractView) -> Result<()> {
		validate_retained_native_profile_scope(contract, &self.profile)?;
		if self.profile.catalog_sha256 != contract.sha256()
			|| self.worker.catalog_sha256 != self.profile.catalog_sha256
		{
			bail!("original HIA observation differs from its reviewed catalogue");
		}
		Ok(())
	}
}

fn validate_retained_native_profile_scope(
	contract: ContractView,
	profile: &HiaWorkerProfile,
) -> Result<()> {
	let selected = profile_contract(profile)?;
	if contract.is_macos_scalar() != selected.is_macos_scalar()
		|| contract.is_linux_owned() != selected.is_linux_owned()
	{
		bail!("original HIA owner changed its explicit ordinary execution mode");
	}
	if profile.selfhost_module_profile.is_some() && !contract.permits_module_profiles() {
		bail!("historical HIA owner introduced a v9 module selection absent from its reviewed catalogue");
	}
	if !contract.requires_native_selection_binding()
		&& serde_json::to_value(profile)?
			.as_object()
			.context("frozen HIA profile is not an object")?
			.keys()
			.any(|name| name.starts_with("selfhost_") || name.starts_with("hosted_scalar_object_"))
	{
		bail!("historical HIA owner introduced a native producer selection absent from its reviewed catalogue");
	}
	Ok(())
}

#[cfg(test)]
fn validate_result_bindings(
	tool: &str,
	arguments: &Value,
	response: &Value,
	profile: &HiaWorkerProfile,
) -> Result<()> {
	validate_result_bindings_with_contract(
		ContractView::current(),
		tool,
		arguments,
		response,
		profile,
	)
}

fn validate_result_bindings_with_contract(
	contract: ContractView,
	tool: &str,
	arguments: &Value,
	response: &Value,
	profile: &HiaWorkerProfile,
) -> Result<()> {
	validate_retained_native_profile_scope(contract, profile)?;
	if contract.is_macos_scalar() {
		macos_scalar::validate_result(tool, arguments, response, profile)?;
	}
	linux_owned::validate_result(tool, arguments, response, profile)?;
	if response["status"] != "completed" {
		return Ok(());
	}
	if profile.selfhost_module_profile.is_some()
		&& matches!(
			tool,
			"hia_evaluate" | "hia_adopt" | "hia_rollback" | "hia_slot_status"
		) {
		bail!("HIA module object delivery does not admit completed execution, activation or slot access");
	}
	if profile.hosted_scalar_object_profile.is_some()
		&& matches!(tool, "hia_evaluate" | "hia_adopt" | "hia_rollback")
	{
		bail!("HIA hosted scalar object delivery does not admit completed execution or activation");
	}
	if profile.typed_scalar_workspace_profile.is_some()
		&& matches!(tool, "hia_evaluate" | "hia_adopt" | "hia_rollback")
	{
		bail!("HIA Typed workspace delivery does not admit completed execution or activation");
	}
	validate_complete_pipeline_request_scope(tool, arguments, profile)?;
	let result = &response["result"];
	if matches!(tool, "hia_evaluate" | "hia_adopt") {
		match profile.scalar_call_execution_profile {
			Some(selected)
				if result["scalar_call_execution_profile"] == selected.as_str()
					&& result.get("selfhost_execution_profile").is_none() => {}
			None if result.get("scalar_call_execution_profile").is_none() => {}
			_ => bail!(
				"HIA result differs from the administrator-selected scalar-call execution profile"
			),
		}
	} else if result.get("scalar_call_execution_profile").is_some() {
		bail!(
			"HIA result introduced a scalar-call execution marker outside evaluation or adoption"
		);
	}
	if matches!(tool, "hia_emit" | "hia_verify") {
		match profile.complete_pipeline_source_profile {
			Some(source)
				if result["complete_pipeline_source_profile"] != source.as_str()
					|| result["target_triple"] != "x86_64-unknown-linux-gnu"
					|| result["object_format"] != "elf" =>
			{
				bail!("HIA result differs from the selected complete pipeline source profile or target");
			}
			None if result.get("complete_pipeline_source_profile").is_some() => {
				bail!("HIA result introduced an unselected complete pipeline source producer");
			}
			_ => {}
		}
	} else if result.get("complete_pipeline_source_profile").is_some() {
		bail!("HIA result introduced a complete pipeline source marker outside emission or verification");
	}
	// Verification has no emission-profile marker in the unchanged public schema.
	// Keep the main-line refusal while adding separately selected ARM result fields.
	if tool == "hia_verify" && result.get("hosted_scalar_object_profile").is_some() {
		bail!("HIA verification introduced an unsupported emitted-target marker");
	}
	if matches!(tool, "hia_emit" | "hia_verify") {
		match profile.typed_scalar_workspace_profile {
			Some(typed)
				if result["typed_scalar_workspace_profile"] != typed.as_str()
					|| result["target_triple"] != "x86_64-unknown-linux-gnu"
					|| result["object_format"] != "elf" =>
			{
				bail!("HIA result differs from the selected Typed workspace profile or target");
			}
			None if result.get("typed_scalar_workspace_profile").is_some() => {
				bail!("HIA result introduced an unselected Typed workspace producer");
			}
			_ => {}
		}
	} else if result.get("typed_scalar_workspace_profile").is_some() {
		bail!("HIA result introduced a Typed workspace marker outside emission or verification");
	}
	if matches!(tool, "hia_emit" | "hia_verify") {
		match profile.hosted_scalar_object_owner_profile {
			Some(owner) => {
				let target = profile
					.hosted_scalar_object_profile
					.context("HIA native ARM owner result lost its selected target")?;
				if result["hosted_scalar_object_owner_profile"] != owner.as_str()
					|| result["target_triple"] != target.target_triple()
					|| result["object_format"] != target.object_format()
				{
					bail!("HIA result differs from the selected native ARM owners or target");
				}
			}
			None if result.get("hosted_scalar_object_owner_profile").is_some() => {
				bail!("HIA result introduced unselected native ARM owners");
			}
			_ => {}
		}
	} else if result.get("hosted_scalar_object_owner_profile").is_some() {
		bail!("HIA result introduced a native ARM owner marker outside emission or verification");
	}
	if matches!(tool, "hia_emit" | "hia_verify") {
		if let Some(proof) = profile.hosted_scalar_object_proof_profile {
			let target = profile
				.hosted_scalar_object_profile
				.context("HIA supplied ARM object proof lost its selected target")?;
			if result["hosted_scalar_object_proof_profile"] != proof.as_str()
				|| result["target_triple"] != target.target_triple()
				|| result["object_format"] != target.object_format()
			{
				bail!("HIA result differs from the selected supplied ARM object proof profile or target");
			}
		} else if result.get("hosted_scalar_object_proof_profile").is_some()
			|| (tool == "hia_verify"
				&& profile.hosted_scalar_object_owner_profile.is_none()
				&& profile.typed_scalar_workspace_profile.is_none()
				&& profile.complete_pipeline_source_profile.is_none()
				&& ["target_triple", "object_format"]
					.iter()
					.any(|field| result.get(*field).is_some()))
		{
			bail!("HIA result introduced an unselected supplied ARM object proof profile");
		}
	}
	let fields: &[&str] = match tool {
		"hia_read" => &["artifact"],
		"hia_context" => &["compiler_profile", "target_profile"],
		"hia_inspect" => &["program"],
		"hia_verify" => &["candidate", "subject"],
		"hia_emit" => &["candidate", "backend_profile"],
		"hia_evaluate" => &["baseline_artifact", "candidate_artifact"],
		"hia_adopt" | "hia_rollback" => &["target_slot"],
		"hia_slot_status" => &["catalog_sha256", "request_key", "target_slot"],
		_ => &[],
	};
	for field in fields {
		if result[field] != arguments[field] {
			bail!("HIA result is bound to a different {field}");
		}
	}
	if tool == "hia_slot_status" {
		if profile.typed_scalar_workspace_profile.is_some() {
			bail!("HIA Typed workspace delivery does not admit completed slot observation");
		}
		if result["catalog_sha256"] != profile.catalog_sha256
			|| result["snapshot_is_adoption_authority"] != false
		{
			bail!("HIA slot observation changed its catalogue or authority boundary");
		}
		for field in ["generation", "epoch"] {
			result["current"][field]
				.as_str()
				.context("HIA slot observation omitted its current version")?
				.parse::<u64>()
				.context("HIA slot observation current version exceeds u64")?;
		}
		let leases = result["in_flight_leases"]
			.as_u64()
			.context("HIA slot observation lease count is not an exact u64")?;
		match result["present"].as_bool() {
			Some(false)
				if result["current"] == json!({"generation":"0", "epoch":"0"})
					&& result["active_artifact"].is_null()
					&& result["context"].is_null()
					&& leases == 0 => {}
			Some(true) if !result["active_artifact"].is_null() && !result["context"].is_null() => {}
			_ => bail!("HIA slot observation has an inconsistent presence state"),
		}
		let observation = &result["native_observation"];
		let journal = &observation["journal"];
		let ledger = &observation["slot_ledger"];
		if profile.native_helpers_sha256.is_none() && (!journal.is_null() || !ledger.is_null()) {
			bail!("HIA slot observation introduced an unselected native helper");
		}
		if !journal.is_null() {
			// This is the HIA journal's canonical service binding, distinct from
			// the Runtime worker envelope digest. Exact retries retain this
			// original observation; no new entry is inferred from a replay.
			let mut binding = json!({"tool":tool, "arguments":arguments});
			if profile.selfhost_execution_profile.is_some() {
				binding["selfhost_execution_backend"] = json!(profile.backend_sha256);
			}
			if journal["request_digest"] != sha256(&canonical(&binding)?) {
				bail!("HIA slot journal observation belongs to a different original request");
			}
		}
		// A bundle may select either helper independently. The pinned worker
		// validates its member manifests and loaded images; this controller
		// binds the complete bundle hash, without inventing member identities
		// from that hash or promoting this observation into a machine proof.
	}
	if tool == "hia_emit" {
		let selfhost = profile.selfhost_compiler_manifest.is_some();
		let expected = if profile.complete_pipeline_source_profile.is_some() {
			"hia-native-complete-pipeline-source"
		} else if profile.typed_scalar_workspace_profile.is_some() {
			"hia-native-typed-modules"
		} else if profile.hosted_scalar_object_owner_profile.is_some() {
			"hia-native-arm64"
		} else if selfhost {
			"hia-selfhost"
		} else {
			"hia-direct"
		};
		if result["codegen_backend"] != expected {
			bail!("HIA emission changed the administrator-selected producer");
		}
		if profile.selfhost_module_profile.is_some()
			&& [
				"linker_used",
				"native_execution_observed",
				"adopted",
				"llvm_codegen_used",
				"external_assembler_used",
			]
			.iter()
			.any(|field| result[*field] != false)
		{
			bail!("HIA module emission changed its unexecuted object-only scope");
		}
		if profile.complete_pipeline_source_profile.is_some()
			&& [
				"linker_used",
				"native_execution_observed",
				"adopted",
				"llvm_codegen_used",
				"external_assembler_used",
			]
			.iter()
			.any(|field| result[*field] != false)
		{
			bail!("HIA complete pipeline source emission changed its unexecuted object scope");
		}
		if profile.scalar_call_execution_profile.is_some()
			&& (arguments["output_kind"] != "shared"
				|| arguments["codegen"]["kind"] != "canonical"
				|| result["linker_used"] != true
				|| result["native_execution_observed"] != false
				|| result["adopted"] != false
				|| result["llvm_codegen_used"] != false
				|| result["external_assembler_used"] != false)
		{
			bail!(
				"HIA scalar-call emission differs from its canonical unexecuted shared ELF scope"
			);
		}
		if profile.typed_scalar_workspace_profile.is_some()
			&& (arguments["output_kind"] != "executable"
				|| arguments["codegen"]["kind"] != "canonical"
				|| arguments["verification_receipts"]
					.as_array()
					.is_none_or(|items| items.is_empty())
				|| result["linker_used"] != true
				|| result["native_execution_observed"] != false
				|| result["adopted"] != false
				|| result["llvm_codegen_used"] != false
				|| result["external_assembler_used"] != false)
		{
			bail!("HIA Typed workspace emission differs from its canonical unexecuted ELF scope");
		}
		if profile.typed_scalar_workspace_profile.is_none()
			&& arguments["output_kind"] == "executable"
		{
			bail!("HIA executable delivery requires the explicit Typed workspace producer");
		}
		let delivery = profile.selfhost_delivery_profile.as_deref();
		if selfhost {
			let kind = if delivery.is_some() {
				"shared"
			} else {
				"object"
			};
			let codegen = if delivery == Some(SELFHOST_SCALAR_LEAF_DELIVERY) {
				"explicit_scalar_leaf"
			} else {
				"canonical"
			};
			if arguments["output_kind"] != kind
				|| arguments["codegen"]["kind"] != codegen
				|| result["linker_used"] != json!(delivery.is_some())
			{
				bail!(
					"HIA selfhost emission differs from the selected delivery and codegen profile"
				);
			}
		}
		match delivery {
			Some(selected) if result["selfhost_delivery_profile"] == selected => {}
			None if result.get("selfhost_delivery_profile").is_none() => {}
			_ => bail!("HIA emission changed the administrator-selected delivery profile"),
		}
		if let Some(hosted) = profile.hosted_scalar_object_profile {
			if result["hosted_scalar_object_profile"] != hosted.as_str()
				|| result["target_triple"] != hosted.target_triple()
				|| result["object_format"] != hosted.object_format()
				|| arguments["output_kind"] != "object"
				|| arguments["codegen"]["kind"] != "canonical"
				|| result["linker_used"] != false
				|| result["native_execution_observed"] != false
				|| result["adopted"] != false
			{
				bail!(
					"HIA hosted scalar emission differs from its selected object target and scope"
				);
			}
		} else if result.get("hosted_scalar_object_profile").is_some()
			|| (profile.typed_scalar_workspace_profile.is_none()
				&& profile.complete_pipeline_source_profile.is_none()
				&& ["target_triple", "object_format"]
					.iter()
					.any(|field| result.get(*field).is_some()))
		{
			bail!("HIA emission introduced an unselected hosted scalar target");
		}
	}
	if tool == "hia_verify" {
		let claims = arguments["claims"]
			.as_array()
			.context("HIA verification request omitted its claims")?;
		let hosted_core = arguments["subject"]["kind"] == "core"
			&& claims.iter().all(|claim| claim == "core_admission");
		let hosted_native_proof = profile.hosted_scalar_object_profile.is_some()
			&& profile.hosted_scalar_object_proof_profile.is_some()
			&& arguments["subject"]["kind"] == "native_artifact"
			&& claims.len() == 1
			&& claims[0] == "lowering_refinement";
		if profile.hosted_scalar_object_profile.is_some() && !hosted_core && !hosted_native_proof {
			bail!("HIA hosted scalar verification differs from its explicit Core or supplied-object proof scope");
		}
		if profile.typed_scalar_workspace_profile.is_some()
			&& (arguments["subject"] != json!({"kind":"core"})
				|| claims.len() != 1
				|| claims[0] != "core_admission"
				|| !arguments["base_program"].is_null())
		{
			bail!("HIA Typed workspace verification admits only its canonical Core, without machine or equivalence claims");
		}
		let checks = result["checks"]
			.as_array()
			.context("HIA verification result omitted its scoped checks")?;
		if checks.len() != claims.len()
			|| claims.iter().any(|claim| {
				checks
					.iter()
					.filter(|check| check["claim"] == *claim)
					.count() != 1
			}) {
			bail!("HIA verification result changed its requested claims");
		}
		let subject = arguments["subject"]
			.as_object()
			.context("HIA verification request omitted its subject")?;
		let mut installation = json!({
			"worker_sha256":profile.worker_sha256,
			"backend_sha256":profile.backend_sha256,
			"catalog_sha256":profile.catalog_sha256
		});
		// The 61325 checker exposed only these three installation identities.
		// Its helper package remains bound by the complete original owner and
		// the WorkerReport envelope; never rewrite its original proof object.
		if contract.requires_native_selection_binding() {
			if let Some(digest) = selected_native_helpers_sha256(profile)? {
				installation["native_helpers_sha256"] = json!(digest);
			}
		}
		// Bind the proof selection to the admitted bundle, including its absence.
		// A valid digest string alone does not identify the configured checker.
		let native_selection_sha256 = sha256(&canonical(&json!({
			"schema":"hepta.hia.agent.proof-native-selection.v1",
			"native_helpers_sha256":selected_native_helpers_sha256(profile)?
		}))?);
		for check in checks {
			if profile.scalar_call_execution_profile.is_some()
				&& matches!(check["status"].as_str(), Some("proved" | "refuted"))
				&& check["claim"] == "lowering_refinement"
				&& (subject.get("kind") != Some(&json!("native_artifact"))
					|| !arguments["base_program"].is_null()
					|| check["checker"]["method"] != SCALAR_CALL_REFINEMENT_METHOD
					|| check["checker"]["name"] != SCALAR_CALL_REFINEMENT_CHECKER)
			{
				bail!("HIA scalar-call refinement differs from its independent supplied-ELF checker and exact native subject");
			}
			if profile.complete_pipeline_source_profile.is_some()
				&& (check["claim"] != "core_admission"
					|| check["checker"]["method"] != "core_admission")
			{
				bail!(
					"HIA complete pipeline source admission changed its Core-only checker method"
				);
			}
			if profile.typed_scalar_workspace_profile.is_some()
				&& (check["claim"] != "core_admission"
					|| check["checker"]["method"] != "core_admission")
			{
				bail!("HIA Typed workspace admission changed its Core-only checker method");
			}
			let selected_method = match profile.selfhost_delivery_profile.as_deref() {
				Some(SELFHOST_SCALAR_SHARED_DELIVERY) => {
					Some("independent_selfhost_scalar_shared_validation")
				}
				Some(SELFHOST_SCALAR_LEAF_DELIVERY) => {
					Some("independent_selfhost_scalar_leaf_validation")
				}
				_ => None,
			};
			let method = check["checker"]["method"].as_str();
			if method == Some(SCALAR_CALL_EQUIVALENCE_METHOD)
				&& profile.scalar_call_execution_profile.is_none()
			{
				bail!(
					"HIA scalar-call Core equivalence requires its original scalar-call selection"
				);
			}
			let selfhost_method = matches!(
				method,
				Some("independent_selfhost_scalar_shared_validation")
					| Some("independent_selfhost_scalar_leaf_validation")
			);
			if selfhost_method && method != selected_method
				|| selected_method.is_some()
					&& check["claim"] == "lowering_refinement"
					&& check["status"] == "proved"
					&& subject.get("kind") == Some(&json!("native_artifact"))
					&& method != selected_method
			{
				bail!("HIA proof method differs from the selected scalar shared delivery");
			}
			if (check["checker"]["method"] == HOSTED_ARM64_SUPPLIED_OBJECT_METHOD)
				!= hosted_native_proof
			{
				bail!("HIA supplied ARM object proof method differs from its explicit selection");
			}
			if hosted_native_proof
				&& check["checker"]["name"] != HOSTED_ARM64_SUPPLIED_OBJECT_CHECKER
			{
				bail!("HIA supplied ARM object proof changed its identified checker entry");
			}
			if profile.hosted_scalar_object_proof_profile.is_some()
				&& hosted_core
				&& check["checker"]["method"] != "core_admission"
			{
				bail!("HIA selected ARM Core admission changed its checker method");
			}
			if hosted_native_proof && matches!(check["status"].as_str(), Some("proved" | "refuted"))
			{
				let checker = &check["checker"];
				let solver = &checker["solver"];
				if !checker["auxiliary_checker_sha256"]
					.as_str()
					.is_some_and(super::rea_provider::is_sha256)
					|| solver["name"] != "Z3"
					|| solver["version"] != "4.15.4"
					|| !["binding_sha256", "library_sha256"].iter().all(|field| {
						solver[field]
							.as_str()
							.is_some_and(super::rea_provider::is_sha256)
					}) {
					bail!("HIA supplied ARM object conclusion lacks its exact checker and pinned solver identity");
				}
			}
			if method == Some(SCALAR_CALL_EQUIVALENCE_METHOD)
				&& matches!(check["status"].as_str(), Some("proved" | "refuted"))
			{
				let checker = &check["checker"];
				let solver = &checker["solver"];
				if !checker["auxiliary_checker_sha256"]
					.as_str()
					.is_some_and(super::rea_provider::is_sha256)
					|| solver["name"] != "Z3"
					|| solver["version"] != "4.15.4"
					|| !["binding_sha256", "library_sha256"].iter().all(|field| {
						solver[field]
							.as_str()
							.is_some_and(super::rea_provider::is_sha256)
					}) {
					bail!("HIA scalar-call Core equivalence conclusion lacks its checker and pinned solver identity");
				}
			}
			for (field, value) in subject {
				if check["subject"][field] != *value {
					bail!("HIA proof scope changed its selected {field}");
				}
			}
			for field in ["candidate", "base_program", "context"] {
				if check["subject"][field] != arguments[field] {
					bail!("HIA proof scope is bound to a different {field}");
				}
			}
			if check["subject"]["base_core_sha256"].is_null() != arguments["base_program"].is_null()
			{
				bail!("HIA proof scope changed whether a base Core was selected");
			}
			if check["property"]["id"] != check["claim"]
				|| check["profile"] != arguments["validation_profile"]
				|| check["validator"] != arguments["validation_profile"]
			{
				bail!("HIA proof property or validation profile differs from its request");
			}
			if check["checker"]["installation"] != installation {
				bail!("HIA proof checker differs from the admitted installation");
			}
			if contract.requires_native_selection_binding() {
				if check["checker"]["native_selection_sha256"].as_str()
					!= Some(native_selection_sha256.as_str())
				{
					bail!("HIA proof native selection differs from the admitted installation");
				}
			} else if check["checker"].get("native_selection_sha256").is_some() {
				bail!("historical HIA proof introduced a native selection binding absent from its reviewed catalogue");
			}
		}
	}
	if matches!(tool, "hia_evaluate" | "hia_adopt") {
		match profile.selfhost_execution_profile.as_deref() {
			Some(selected)
				if matches!(
					selected,
					SELFHOST_SCALAR_SHARED_EXECUTION | SELFHOST_SCALAR_LEAF_EXECUTION
				) && result["selfhost_execution_profile"] == selected => {}
			None if result.get("selfhost_execution_profile").is_none() => {}
			_ => bail!("HIA result differs from the administrator-selected execution profile"),
		}
		if profile.selfhost_delivery_profile.is_some()
			&& !matches!(
				profile.selfhost_execution_profile.as_deref(),
				Some(SELFHOST_SCALAR_SHARED_EXECUTION) | Some(SELFHOST_SCALAR_LEAF_EXECUTION)
			) {
			bail!("HIA scalar shared delivery does not support evaluation or adoption");
		}
	}
	if tool == "hia_describe" {
		if result["catalog_sha256"] != profile.catalog_sha256 {
			bail!("HIA discovery changed the admitted catalog identity");
		}
		if result.get("observation_key") != arguments.get("observation_key") {
			bail!("HIA discovery result is bound to a different observation_key");
		}
	}
	if tool == "hia_resource_read" && result["artifact"]["uri"] != arguments["uri"] {
		bail!("HIA resource result changed its exact issued URI");
	}
	if tool == "hia_candidate" {
		let workspace_import = typed_workspace_import(arguments);
		if profile.typed_scalar_workspace_profile.is_some() != workspace_import {
			bail!("HIA candidate changed the administrator-selected Typed workspace import scope");
		}
		let base = if arguments["change"]["kind"] == "patch" {
			&arguments["change"]["base_program"]
		} else {
			&Value::Null
		};
		if result["base_program"] != *base {
			bail!("HIA candidate result changed its selected base");
		}
	}
	if matches!(tool, "hia_adopt" | "hia_rollback") {
		if result["previous"] != arguments["expected_current"] {
			bail!("HIA version result changed its compare-and-swap predecessor");
		}
		// A matching predecessor alone cannot authenticate a transition: an
		// old epoch would allow an ABA replay even with valid request pins.
		let next_epoch = arguments["expected_current"]["epoch"]
			.as_str()
			.and_then(|epoch| epoch.parse::<u64>().ok())
			.and_then(|epoch| epoch.checked_add(1))
			.context("HIA completed version result cannot advance its u64 epoch")?
			.to_string();
		if result["current"]["epoch"].as_str() != Some(next_epoch.as_str()) {
			bail!("HIA version result did not advance the expected epoch exactly once");
		}
		if tool == "hia_rollback"
			&& result["current"]["generation"] != arguments["retained_generation"]
		{
			bail!("HIA rollback result changed its selected retained generation");
		}
		if tool == "hia_adopt" {
			let previous = arguments["expected_current"]["generation"]
				.as_str()
				.context("HIA adoption predecessor omitted its generation")?
				.parse::<u64>()?;
			let current = result["current"]["generation"]
				.as_str()
				.context("HIA adoption result omitted its generation")?
				.parse::<u64>()?;
			// After rollback, retained versions can exceed the active version.
			// The owner allocates above all of them, not necessarily previous+1.
			if current <= previous {
				bail!("HIA adoption result did not allocate a fresh generation");
			}
		}
	}
	if tool == "hia_adopt" && result["active_artifact"] != arguments["candidate_artifact"] {
		bail!("HIA adoption result changed its selected native artifact");
	}
	Ok(())
}

#[cfg(test)]
fn validate_report(prepared: &PreparedRequest, stdout: &[u8], exit_code: i32) -> Result<Value> {
	validate_report_with_contract(ContractView::current(), prepared, stdout, exit_code)
}

fn validate_report_with_contract(
	contract: ContractView,
	prepared: &PreparedRequest,
	stdout: &[u8],
	exit_code: i32,
) -> Result<Value> {
	prepared.require_observation_contract(contract)?;
	if stdout.len() > MAX_WORKER_BYTES {
		bail!("HIA worker report exceeds its retention bound");
	}
	let report: WorkerReport =
		serde_json::from_slice(stdout).context("HIA worker omitted a complete typed report")?;
	let request = &prepared.worker;
	if exit_code != 0
		|| report.schema != "hia-agent-worker-report-v1"
		|| !report.complete
		|| report.tool != request.tool
		|| report.request_sha256 != request.request_sha256
		|| report.profile_sha256 != request.profile_sha256
		|| report.catalog_sha256 != request.catalog_sha256
		|| report.worker_sha256 != prepared.profile.worker_sha256
		|| report.backend_sha256 != prepared.profile.backend_sha256
		|| report.native_helpers_sha256.as_deref()
			!= selected_native_helpers_sha256(&prepared.profile)?
	{
		bail!("HIA terminal report does not match the exact admitted request and installed code");
	}
	if !matches!(
		report.response["status"].as_str(),
		Some("completed" | "rejected")
	) {
		bail!("HIA worker report did not publish a terminal domain result");
	}
	contract.validate_output(&request.tool, &report.response)?;
	validate_result_bindings_with_contract(
		contract,
		&request.tool,
		&request.arguments,
		&report.response,
		&prepared.profile,
	)?;
	Ok(report.response)
}

fn operation(prepared: &PreparedRequest, raw: &Value) -> Result<Value> {
	let job = raw
		.get("job")
		.context("native owner omitted original job record")?;
	let id = job["id"]
		.as_str()
		.context("native owner omitted original job identity")?;
	if !valid_name(id)
		|| job["host"] != prepared.params.host
		|| job["idempotency_key"].as_str() != prepared.params.idempotency_key.as_deref()
		|| job["request_digest"] != super::runtime::jobs::request_digest(&prepared.params)?
	{
		bail!("native owner record differs from the admitted HIA job");
	}
	Ok(json!({"host":prepared.params.host,"job_id":id,
		"request_sha256":prepared.worker.request_sha256,"report_artifact":null}))
}

#[cfg(test)]
fn pending(
	prepared: &PreparedRequest,
	operation: Value,
	error: Option<(&str, &str)>,
) -> Result<Value> {
	pending_with_contract(ContractView::current(), prepared, operation, error)
}

fn pending_with_contract(
	contract: ContractView,
	prepared: &PreparedRequest,
	operation: Value,
	error: Option<(&str, &str)>,
) -> Result<Value> {
	prepared.require_observation_contract(contract)?;
	let mut response = json!({"contract_version":hia_contract::CONTRACT_VERSION,
		"request_id":format!("hia_{}",prepared.worker.request_sha256),
		"status":if error.is_some() { "unknown" } else { "accepted" },"operation":operation});
	if let Some((code, message)) = error {
		response["error"] = json!({"code":code,"phase":"runtime_observation","message":message,
			"retry_action":"observe_original","details_artifact":null});
	}
	contract.validate_output(&prepared.worker.tool, &response)?;
	Ok(response)
}

#[cfg(test)]
fn observation_unavailable(
	prepared: &PreparedRequest,
	operation: Value,
	error: &anyhow::Error,
) -> Result<Value> {
	observation_unavailable_with_contract(ContractView::current(), prepared, operation, error)
}

fn observation_unavailable_with_contract(
	contract: ContractView,
	prepared: &PreparedRequest,
	operation: Value,
	error: &anyhow::Error,
) -> Result<Value> {
	let diagnostic = crate::native::observation_failure_diagnostic(error);
	// Neither the source error nor request stdin is safe to print here. The
	// diagnostic contains only fixed labels and bounded numeric observations.
	tracing::warn!(
		host = %prepared.params.host,
		job_id = operation["job_id"].as_str().unwrap_or("unavailable"),
		request_sha256 = %prepared.worker.request_sha256,
		diagnostic = %diagnostic,
		"Original HIA output observation failed"
	);
	let message = format!(
		"Complete terminal output could not be authenticated. {diagnostic}. Observe this exact original request; a disconnected observation does not establish termination."
	);
	pending_with_contract(
		contract,
		prepared,
		operation,
		Some(("HIA_OBSERVATION_UNAVAILABLE", &message)),
	)
}

fn admission_failure(
	tool: &str,
	arguments: &Value,
	config: &RuntimeConfig,
	error: &anyhow::Error,
) -> Result<Value> {
	let catalog_changed = !matches!(tool, "hia_describe" | "hia_resource_read")
		&& config
			.hia_worker
			.as_ref()
			.is_some_and(|profile| arguments["catalog_sha256"] != profile.catalog_sha256);
	let digest = sha256(&canonical(&json!({"tool":tool,"arguments":arguments}))?);
	let message: String = error.to_string().chars().take(2048).collect();
	let response = json!({"contract_version":hia_contract::CONTRACT_VERSION,
		"request_id":format!("hia_{digest}"),"status":"rejected",
		"error":{"code":if catalog_changed { "HIA_CATALOG_CHANGED" }
			else if error.downcast_ref::<TypedWorkspaceScopeError>().is_some() { "E_HIA_TYPED_WORKSPACE_PROFILE" }
			else if error.downcast_ref::<CompletePipelineScopeError>().is_some() { "E_HIA_COMPLETE_PIPELINE_PROFILE" }
			else { "HIA_ADMISSION_REFUSED" },
			"phase":"runtime_admission","message":message,
			"retry_action":if catalog_changed { "refresh_context" } else { "correct_input" },"details_artifact":null}});
	selected_contract(config)?.validate_output(tool, &response)?;
	Ok(response)
}

/// Existing bindings never enter an execution path, including after cancellation.
async fn execute_legacy(tool: &str, arguments: Value, workdir: &Path) -> Result<Value> {
	let config = runtime_config()?;
	let prepared = match prepare_request(config, tool, arguments.clone(), workdir) {
		Ok(prepared) => prepared,
		Err(error) => return admission_failure(tool, &arguments, config, &error),
	};
	let original = crate::native::observe_hia_request(prepared.params.clone()).await?;
	let raw = match original {
		Some(raw) => raw,
		None => {
			// This variant forbids relaunch of an uncertain binding even if a
			// simultaneous request wins the owner lock after our observation.
			crate::native::execute_or_observe_with_entry(prepared.params.clone(), |_| Ok(()))
				.await?
		}
	};
	let raw: Value =
		serde_json::from_str(&raw).context("native owner returned an invalid observation")?;
	observe_prepared(prepared, raw).await
}

async fn observe_prepared(prepared: PreparedRequest, raw: Value) -> Result<Value> {
	let contract = profile_contract(&prepared.profile)?;
	observe_prepared_with_contract(contract, prepared, raw).await
}

fn incomplete_observation_with_contract(
	contract: ContractView,
	prepared: &PreparedRequest,
	operation: Value,
	raw: &Value,
) -> Result<Value> {
	// A new start returns job + launch, without a status field. The jobs
	// owner records an unconfirmed launch as launch_unknown; a later read
	// may have no terminal proof without changing that original outcome.
	let uncertain = raw["status"]["effect_outcome"] == "unknown"
		|| raw["status"]["outcome"] == "unknown"
		|| raw["launch"]["outcome"] == "unknown"
		|| matches!(
			raw["job"]["launch_state"].as_str(),
			Some("unknown" | "launch_unknown")
		);
	pending_with_contract(contract, prepared, operation, uncertain.then_some((
		"HIA_OPERATION_UNKNOWN",
		"The original job has no confirmed terminal outcome. Observe this same tool and request key; do not allocate a replacement.",
	)))
}

async fn observe_prepared_with_contract(
	contract: ContractView,
	prepared: PreparedRequest,
	raw: Value,
) -> Result<Value> {
	prepared.require_observation_contract(contract)?;
	let original_operation = operation(&prepared, &raw)?;
	match crate::native::observe_terminal_output_after_observation(
		&prepared.params,
		MAX_WORKER_BYTES,
		&raw,
	)
	.await
	{
		Ok(Some(output)) => {
			if !output.matches_request(&prepared.params)?
				|| output.job_id() != original_operation["job_id"]
			{
				return pending_with_contract(contract, &prepared, original_operation, Some(("HIA_OWNER_BINDING_MISMATCH", "Original native output binding changed; keep this request unchanged and observe it.")));
			}
			let exit_code = output.exit_code();
			let succeeded = output.outcome() == crate::native::NativeJobOutcome::Succeeded;
			let (stdout, _stderr) = output.into_streams();
			if !succeeded {
				return pending_with_contract(contract, &prepared, original_operation, Some(("HIA_WORKER_TERMINATED", "Original worker terminated without a successful bound domain report. Its operation remains available through process_status/read; do not relaunch it.")));
			}
			match validate_report_with_contract(contract, &prepared, &stdout, exit_code) {
				Ok(response) if response["status"] == "rejected"
					&& matches!(response["error"]["code"].as_str(), Some("E_HIA_REQUEST_UNKNOWN" | "E_HIA_TERMINATION_UNKNOWN")) => {
					pending_with_contract(contract, &prepared, original_operation, Some(("HIA_REQUEST_UNKNOWN", "The worker retained an uncertain durable intent or could not confirm native-child termination. Its original operation is preserved; do not repeat the effect with a new key.")))
				}
				Ok(response) => Ok(response),
				Err(_) => pending_with_contract(contract, &prepared, original_operation, Some(("HIA_REPORT_INVALID", "Original worker report is incomplete, mismatched or outside the declared schema. No domain success is admitted; retain and inspect this original job."))),
			}
		}
		Ok(None) => {
			incomplete_observation_with_contract(contract, &prepared, original_operation, &raw)
		}
		Err(error) => {
			observation_unavailable_with_contract(contract, &prepared, original_operation, &error)
		}
	}
}

fn retained_operation(owner: &super::runtime::hia_release_owner::FrozenOwner) -> Value {
	json!({"host":owner.prepared.params.host,"job_id":owner.job_id,
           "request_sha256":owner.prepared.worker.request_sha256,"report_artifact":null})
}

fn original_job_unavailable(
	contract: ContractView,
	prepared: &PreparedRequest,
	operation: Value,
	ledger: Option<Result<super::runtime::hia_release_ledger::HelperObservation>>,
) -> Result<Value> {
	let mut message = "The complete original binding remains reserved but its native job record is unavailable. Keep this owner and observe it; no replacement execution is permitted.".to_owned();
	if let Some(ledger) = ledger {
		message.push(' ');
		match ledger {
			Ok(observed) => message.push_str(&observed.summary()),
			Err(error) => {
				let diagnostic = match error
					.downcast_ref::<super::runtime::hia_release_ledger::ObservationRefusal>()
				{
					Some(reason) => format!(
						"stage=original_controller_binding cause={}",
						reason.diagnostic()
					),
					None => crate::native::observation_failure_diagnostic(&error),
				};
				message.push_str(&format!(
					"The original installed-release ledger could not be authenticated ({diagnostic}); no lease state or absence is established."
				));
			}
		}
	}
	pending_with_contract(
		contract,
		prepared,
		operation,
		Some(("HIA_ORIGINAL_JOB_UNAVAILABLE", &message)),
	)
}

fn bind_frozen_observation(
	owner: &super::runtime::hia_release_owner::FrozenOwner,
	raw: &Value,
) -> Result<()> {
	if raw["job"]["id"] != owner.job_id {
		bail!("retained original owner has a different native job identity");
	}
	super::runtime::hia_release_binding::validate_observed_execution_protocols(owner, &raw["job"])
}

async fn observe_frozen(
	owner: super::runtime::hia_release_owner::FrozenOwner,
	lock: std::sync::Arc<super::runtime::hia_release_owner::OwnerLock>,
	tool: &str,
	arguments: &Value,
	config: &RuntimeConfig,
) -> Result<Value> {
	let contract = owner.observe_retained(tool, arguments, config)?;
	let operation = retained_operation(&owner);
	match crate::native::observe_request(owner.prepared.params.clone()).await {
		Ok(Some(raw)) => {
			let raw: Value = serde_json::from_str(&raw)
				.context("native original-owner observation is invalid")?;
			if bind_frozen_observation(&owner, &raw).is_err() {
				return pending_with_contract(contract, &owner.prepared, operation, Some(("HIA_OWNER_BINDING_MISMATCH",
                    "The retained original owner has a different native job identity or execution protocol; do not execute or allocate another owner.")));
			}
			let response =
				observe_prepared_with_contract(contract, owner.prepared.clone(), raw).await?;
			let prospective_failure = owner.terminal.is_some() && response["status"] != "completed";
			if (response["status"] == "completed" || prospective_failure) && contract.is_current() {
				// Historical observation never obtains terminal-consumer authority.
				// Domain success does not itself authorize lease release. The
				// private consumer independently binds original owner bytes,
				// native job identity, kernel quiescence and durable proof.
				if super::runtime::jobs::consume_hia_release_terminal(
					owner,
					lock,
					prospective_failure,
				)
				.await
				.is_err()
				{
					tracing::debug!("Original HIA terminal lease remains unconfirmed; retain its owner and evidence");
				}
			}
			Ok(response)
		}
		Ok(None) => {
			// Historical catalogs remain observation-only without new helper authority.
			let ledger = if contract.is_current() {
				Some(super::runtime::jobs::observe_hia_release_ledger(owner.clone(), lock).await)
			} else {
				None
			};
			original_job_unavailable(contract, &owner.prepared, operation, ledger)
		}
		Err(error) => {
			observation_unavailable_with_contract(contract, &owner.prepared, operation, &error)
		}
	}
}

async fn execute_selected(
	tool: &str,
	arguments: Value,
	workdir: &Path,
	config: &RuntimeConfig,
	mutation_lock: Option<std::sync::Arc<super::runtime::hia_release_owner::OwnerLock>>,
) -> Result<Value> {
	use super::runtime::hia_release_owner::{self, Admission, Authority};
	// A complete existing mutation binding was already checked by execute().
	// Only a previously unbound request may read the operator's new manifest.
	if let Some(key) = mutation_owner_key(tool, &arguments)? {
		if super::runtime::jobs::hia_owner_present_any_host(&key).await? {
			bail!("an original HIA owner predates the complete release binding; retain that original job and key, not a replacement release");
		}
	}
	let selected = match super::hia_worker_release::select(config).await {
		Ok(selected) => selected,
		Err(error) => return admission_failure(tool, &arguments, config, &error),
	};
	let mut selected_config = config.clone();
	selected_config.hia_worker = Some(selected.profile);
	let prepared = match prepare_request(&selected_config, tool, arguments.clone(), workdir) {
		Ok(prepared) => prepared,
		Err(error) => return admission_failure(tool, &arguments, config, &error),
	};
	let key = prepared
		.params
		.idempotency_key
		.as_deref()
		.context("selected HIA owner key missing")?;
	let lock = match mutation_lock {
		Some(lock) => lock,
		None => hia_release_owner::acquire(key, true)
			.await?
			.context("selected HIA owner lock unavailable")?,
	};
	if let Some(owner) = lock.read().await? {
		return observe_frozen(owner, lock.clone(), tool, &arguments, config).await;
	}
	let verity_protocol = super::runtime::hia_release_selection::verity::first_admission(
		config,
		selected.terminal.as_ref(),
		&selected.capture,
	)
	.await?;
	let execution_protocol = if verity_protocol.is_none() {
		super::runtime::hia_release_selection::connected::first_admission(
			selected.terminal.as_ref(),
		)?
	} else {
		None
	};
	let admission = std::sync::Arc::new(Admission {
		execution_protocol,
		verity_protocol,
		lock: lock.clone(),
		prepared: prepared.clone(),
		capture: selected.capture,
		ledger: selected.ledger,
		terminal: selected.terminal,
		authority: Authority::capture(config)?,
		tool: tool.to_owned(),
		transport_arguments: arguments.clone(),
	});
	let started = crate::native::execute_hia_release(prepared.params.clone(), admission).await;
	// A partial physical publication keeps the reserved ID. It must never be
	// reported as a clean pre-admission failure followed by another execution.
	let owner = lock.read().await?;
	match (started, owner) {
		(_, Some(owner)) => observe_frozen(owner, lock.clone(), tool, &arguments, config).await,
		(Ok(_), None) => bail!(
			"native job publication lost its complete original HIA owner; no replacement execution"
		),
		(Err(error), None) => admission_failure(tool, &arguments, config, &error),
	}
}

/// A selected mutation first consults its durable original owner. A new
/// operator manifest cannot change the old stdin, profile, host or effect.
pub(super) async fn execute(tool: &str, arguments: Value, workdir: &Path) -> Result<Value> {
	let config = runtime_config()?;
	if let Some(prepared) = legacy_observation::prepare(config, tool, &arguments, workdir)? {
		return legacy_observation::observe(prepared).await;
	}
	if config.hia_native_read.is_some() {
		return super::hia_native_read_provider::execute(tool, arguments, config).await;
	}
	let selected = config.hia_worker.as_ref().is_some_and(|profile| {
		profile.worker_release_manifest.is_some() || profile.worker_release_sha256.is_some()
	});
	let mutation = mutation_owner_key(tool, &arguments)?;
	let mut held = None;
	if let Some(key) = mutation {
		held = super::runtime::hia_release_owner::acquire(&key, selected).await?;
		if let Some(lock) = &held {
			if let Some(owner) = lock.read().await? {
				return observe_frozen(owner, lock.clone(), tool, &arguments, config).await;
			}
		}
	}
	if !selected {
		return execute_legacy(tool, arguments, workdir).await;
	}
	if let Err(error) = hia_contract::validate_input(tool, &arguments) {
		return admission_failure(tool, &arguments, config, &error);
	}
	execute_selected(tool, arguments, workdir, config, held).await
}

pub(super) fn tool_enabled(config: &RuntimeConfig, tool: &str) -> bool {
	if !hia_contract::registered_tool(tool) {
		return false;
	}
	match (&config.hia_worker, &config.hia_native_read) {
		(Some(profile), None) => {
			profile_contract(profile).is_ok_and(|view| view.contains_tool(tool))
				&& linux_owned::tool_permitted(profile, tool)
		}
		(None, Some(_)) => {
			super::hia_native_read_contract::NativeReadSubjectV2::admit_tool(tool).is_ok()
		}
		_ => false,
	}
}

#[cfg(test)]
#[path = "hia_provider_tests.rs"]
mod tests;

#[cfg(all(test, not(hia_c703_native_contract)))]
#[path = "hia_provider_retained_tests.rs"]
pub(crate) mod retained_tests;

#[cfg(test)]
#[path = "hia_slot_status_provider_tests.rs"]
mod slot_status_tests;

#[cfg(test)]
#[path = "hia_describe_provider_tests.rs"]
mod describe_tests;

#[cfg(test)]
#[path = "hia_macos_scalar_provider_tests.rs"]
mod macos_scalar_tests;

#[cfg(test)]
#[path = "hia_linux_owned_provider_tests.rs"]
mod linux_owned_tests;

#[cfg(test)]
#[path = "hia_evaluation_window_provider_tests.rs"]
mod evaluation_window_tests;
