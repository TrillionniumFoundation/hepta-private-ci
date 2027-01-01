// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Optional prospective terminal custody for a newly selected native Worker.
//!
//! This operator-only development profile never changes an existing owner's
//! selection. A missing original observer is a HOLD, not a new capture or launch.
use super::config::{ExecutionMode, HostConfig, Platform, RuntimeConfig};
use super::hia_native_read_installed_success as installed_success;
use super::hia_native_read_success_contract as success;
use super::hia_release_binding::{OriginalReleaseOwner, ReleaseVersion};
use super::hia_release_ledger::PinnedFile;
use super::hia_worker_installed_success as legacy_success;
use super::hia_worker_installed_terminal as legacy_terminal;
use crate::mcp::hia_contract::sha256;
use crate::mcp::hia_worker_release::canonical_lf;
use anyhow::{bail, Context, Result};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use std::path::Path;
use std::time::Duration;

const CAPTURE_SOURCE: &str = include_str!("hia_release_ledger_transport.py");
pub(crate) const MANIFEST_SCHEMA: &str = "hepta.hia.worker-terminal-native-manifest.v1";
pub(crate) const REQUEST_SCHEMA: &str = "hepta.hia.worker-terminal-custody-request.v1";
pub(crate) const POLICY_SOURCE_SHA256: &str =
	"a39f539add17763fe3be21beab2402c70929ba93e47eeeaf9ccd07fe99960f08";
pub(crate) const POLICY_IMAGE_SHA256: &str =
	"65e07083bb99c4466ba8e939f1467345e1d8e66a54749ee6799d0c7be35fda8d";
pub(crate) const COMPILER_IMAGE_SHA256: &str =
	"515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a";
pub(crate) const CURRENT_COMPILER_IMAGE_SHA256: &str =
	"b795b6c7113388d6beb58e0e545164ad1cd03cc30ab07a7786b740efe4b9df96";

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum Profile {
	#[serde(rename = "same-boot-native-terminal-development-v1")]
	SameBootDevelopmentV1,
	#[serde(rename = "same-boot-native-terminal-development-v2")]
	SameBootDevelopmentV2,
	#[serde(rename = "same-boot-system-manager-owned-parent-development-v1")]
	SameBootSystemManagerOwnedParentV1,
	#[serde(rename = "same-boot-system-manager-owned-parent-sudo-n-development-v1")]
	SameBootSystemManagerOwnedParentSudoNV1,
	#[serde(rename = "same-boot-system-manager-installed-gateway-development-v1")]
	SameBootSystemManagerInstalledGatewayV1,
	#[serde(
		rename = "same-boot-legacy-worker-system-manager-installed-gateway-success-development-v1"
	)]
	SameBootLegacyWorkerSystemManagerInstalledGatewaySuccessV1,
	#[serde(
		rename = "same-boot-legacy-worker-system-manager-installed-gateway-terminal-development-v1"
	)]
	SameBootLegacyWorkerSystemManagerInstalledGatewayTerminalV1,
	#[serde(
		rename = "same-boot-native-read-system-manager-owned-parent-success-sudo-n-development-v1"
	)]
	SameBootNativeReadSystemManagerOwnedParentSuccessSudoNV1,
	#[serde(
		rename = "same-boot-native-read-system-manager-installed-gateway-success-development-v1"
	)]
	SameBootNativeReadSystemManagerInstalledGatewaySuccessV1,
}

/// Frozen transport authority, never a caller-supplied privileged argument.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub(crate) enum ManagerScope {
	#[serde(rename = "system-manager-owned-parent-v1")]
	SystemManagerOwnedParentV1,
	#[serde(rename = "system-manager-owned-parent-sudo-n-v1")]
	SystemManagerOwnedParentSudoNV1,
	#[serde(rename = "system-manager-installed-gateway-v1")]
	SystemManagerInstalledGatewayV1,
	#[serde(rename = "system-manager-installed-gateway-legacy-success-v1")]
	SystemManagerInstalledGatewayLegacySuccessV1,
	#[serde(rename = "system-manager-installed-gateway-legacy-terminal-v1")]
	SystemManagerInstalledGatewayLegacyTerminalV1,
	#[serde(rename = "system-manager-owned-parent-success-sudo-n-v1")]
	SystemManagerOwnedParentSuccessSudoNV1,
	#[serde(rename = "system-manager-installed-gateway-success-v1")]
	SystemManagerInstalledGatewaySuccessV1,
}

impl ManagerScope {
	pub(crate) fn as_str(self) -> &'static str {
		match self {
			Self::SystemManagerOwnedParentV1 => "system-manager-owned-parent-v1",
			Self::SystemManagerOwnedParentSudoNV1 => "system-manager-owned-parent-sudo-n-v1",
			Self::SystemManagerInstalledGatewayV1 => "system-manager-installed-gateway-v1",
			Self::SystemManagerOwnedParentSuccessSudoNV1 => success::MANAGER_SCOPE,
			Self::SystemManagerInstalledGatewaySuccessV1 => installed_success::MANAGER_SCOPE,
			Self::SystemManagerInstalledGatewayLegacySuccessV1 => legacy_success::MANAGER_SCOPE,
			Self::SystemManagerInstalledGatewayLegacyTerminalV1 => legacy_terminal::MANAGER_SCOPE,
		}
	}
}

pub(crate) fn validate_manager_observation_transport(
	scope: Option<ManagerScope>,
	pool_requested: bool,
) -> Result<()> {
	if scope.is_some() && pool_requested {
		bail!("system-manager owned-parent profile does not support the explicitly selected observation pool; no direct fallback");
	}
	Ok(())
}

impl Profile {
	pub(crate) fn is_native_read_success(self) -> bool {
		matches!(
			self,
			Self::SameBootNativeReadSystemManagerOwnedParentSuccessSudoNV1
				| Self::SameBootNativeReadSystemManagerInstalledGatewaySuccessV1
		)
	}

	fn is_legacy_terminal(self) -> bool {
		self == Self::SameBootLegacyWorkerSystemManagerInstalledGatewayTerminalV1
	}

	fn is_legacy_success(self) -> bool {
		self == Self::SameBootLegacyWorkerSystemManagerInstalledGatewaySuccessV1
	}

	fn is_success(self) -> bool {
		self.is_native_read_success() || self.is_legacy_success()
	}

	pub(crate) fn requires_installed_gateway(self) -> bool {
		matches!(
			self,
			Self::SameBootSystemManagerInstalledGatewayV1
				| Self::SameBootNativeReadSystemManagerInstalledGatewaySuccessV1
				| Self::SameBootLegacyWorkerSystemManagerInstalledGatewaySuccessV1
				| Self::SameBootLegacyWorkerSystemManagerInstalledGatewayTerminalV1
		)
	}

	pub(crate) fn validate_version(self, version: ReleaseVersion) -> Result<()> {
		if self.is_native_read_success() && version != ReleaseVersion::NativeReadV2 {
			bail!("native Read success custody cannot be selected by a legacy owner");
		}
		if self.is_legacy_terminal() && version != ReleaseVersion::LegacyV1 {
			bail!("Legacy Worker terminal custody requires the original Legacy owner");
		}
		if self.is_legacy_success() && version != ReleaseVersion::LegacyV1 {
			bail!("Legacy Worker success custody cannot be selected by a native Read owner");
		}
		if self == Self::SameBootSystemManagerInstalledGatewayV1
			&& version != ReleaseVersion::LegacyV1
		{
			bail!("legacy installed gateway custody cannot be selected by a native Read owner");
		}
		Ok(())
	}

	fn manifest_schema(self) -> &'static str {
		if self.is_legacy_terminal() {
			legacy_terminal::MANIFEST_SCHEMA
		} else if self.is_success() {
			success::MANIFEST_SCHEMA
		} else {
			MANIFEST_SCHEMA
		}
	}

	fn request_schema(self) -> &'static str {
		if self.is_legacy_terminal() {
			legacy_terminal::REQUEST_SCHEMA
		} else if self.is_success() {
			success::REQUEST_SCHEMA
		} else {
			REQUEST_SCHEMA
		}
	}

	fn policy_source_sha256(self) -> &'static str {
		if self.is_legacy_terminal() {
			legacy_terminal::POLICY_SOURCE_SHA256
		} else if self.is_success() {
			success::POLICY_SOURCE_SHA256
		} else {
			POLICY_SOURCE_SHA256
		}
	}

	fn policy_image_sha256(self) -> &'static str {
		if self.is_legacy_terminal() {
			legacy_terminal::POLICY_IMAGE_SHA256
		} else if self.is_success() {
			success::POLICY_IMAGE_SHA256
		} else {
			POLICY_IMAGE_SHA256
		}
	}

	fn proof_schema(self) -> &'static str {
		if self.is_legacy_terminal() {
			legacy_terminal::PROOF_SCHEMA
		} else if self.is_success() {
			success::PROOF_SCHEMA
		} else {
			"hepta.hia.worker-terminal-custody-proof.v1"
		}
	}

	fn result_schema(self) -> &'static str {
		if self.is_legacy_terminal() {
			legacy_terminal::RESULT_SCHEMA
		} else if self.is_success() {
			success::RESULT_SCHEMA
		} else {
			"hepta.hia.worker-terminal-custody-result.v1"
		}
	}

	fn accepts_outcome(self, outcome: Option<u64>) -> bool {
		if self.is_legacy_terminal() {
			return matches!(outcome, Some(1..=4));
		}
		matches!(
			(self.is_success(), outcome),
			(true, Some(4)) | (false, Some(1..=3))
		)
	}

	fn compiler_image_sha256(self) -> &'static str {
		match self {
			Self::SameBootDevelopmentV1 => COMPILER_IMAGE_SHA256,
			Self::SameBootDevelopmentV2
			| Self::SameBootSystemManagerOwnedParentV1
			| Self::SameBootSystemManagerOwnedParentSudoNV1
			| Self::SameBootSystemManagerInstalledGatewayV1
			| Self::SameBootLegacyWorkerSystemManagerInstalledGatewaySuccessV1
			| Self::SameBootLegacyWorkerSystemManagerInstalledGatewayTerminalV1
			| Self::SameBootNativeReadSystemManagerOwnedParentSuccessSudoNV1
			| Self::SameBootNativeReadSystemManagerInstalledGatewaySuccessV1 => {
				CURRENT_COMPILER_IMAGE_SHA256
			}
		}
	}

	pub(crate) fn manager_scope(self) -> Option<ManagerScope> {
		match self {
			Self::SameBootSystemManagerOwnedParentV1 => {
				Some(ManagerScope::SystemManagerOwnedParentV1)
			}
			Self::SameBootSystemManagerOwnedParentSudoNV1 => {
				Some(ManagerScope::SystemManagerOwnedParentSudoNV1)
			}
			Self::SameBootSystemManagerInstalledGatewayV1 => {
				Some(ManagerScope::SystemManagerInstalledGatewayV1)
			}
			Self::SameBootLegacyWorkerSystemManagerInstalledGatewayTerminalV1 => {
				Some(ManagerScope::SystemManagerInstalledGatewayLegacyTerminalV1)
			}
			Self::SameBootLegacyWorkerSystemManagerInstalledGatewaySuccessV1 => {
				Some(ManagerScope::SystemManagerInstalledGatewayLegacySuccessV1)
			}
			Self::SameBootNativeReadSystemManagerOwnedParentSuccessSudoNV1 => {
				Some(ManagerScope::SystemManagerOwnedParentSuccessSudoNV1)
			}
			Self::SameBootNativeReadSystemManagerInstalledGatewaySuccessV1 => {
				Some(ManagerScope::SystemManagerInstalledGatewaySuccessV1)
			}
			Self::SameBootDevelopmentV1 | Self::SameBootDevelopmentV2 => None,
		}
	}
}

/// The immutable profile and the physical outcome select one terminal consumer.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum TerminalRoute {
	Normal,
	FailureCustody,
	NativeReadSuccessCustody,
	LegacyWorkerSuccessCustody,
	LegacyWorkerTerminalCustody,
}

pub(crate) fn terminal_route(
	version: ReleaseVersion,
	profile: Option<Profile>,
	physical_failure: bool,
) -> Result<TerminalRoute> {
	if let Some(profile) = profile {
		profile.validate_version(version)?;
		if profile.is_legacy_terminal() {
			return Ok(TerminalRoute::LegacyWorkerTerminalCustody);
		}
		if profile.is_legacy_success() {
			if physical_failure {
				bail!("Legacy Worker success custody cannot consume a failed physical outcome");
			}
			return Ok(TerminalRoute::LegacyWorkerSuccessCustody);
		}
		if profile.is_native_read_success() {
			if physical_failure {
				bail!("the original success custody cannot consume a failed physical outcome");
			}
			return Ok(TerminalRoute::NativeReadSuccessCustody);
		}
		if physical_failure {
			return Ok(TerminalRoute::FailureCustody);
		}
	} else if physical_failure {
		bail!("the failed original child has no selected failure custody");
	}
	Ok(TerminalRoute::Normal)
}

/// Optional administrator configuration, never part of a public tool request.
#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct OperatorProfile {
	pub profile: Profile,
	pub manifest: String,
	pub manifest_sha256: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Manifest {
	pub schema: String,
	pub profile: Profile,
	pub compiler_sha256: String,
	pub policy_source: PinnedFile,
	pub policy_image: PinnedFile,
	pub compiler_input: PinnedFile,
	pub compiler_output: PinnedFile,
	pub compiler_receipt: PinnedFile,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub manager_installation: Option<PinnedFile>,
	pub cold_qualified: bool,
	pub whole_stack_closure: bool,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Capture {
	pub selection: OperatorProfile,
	pub manifest_json: String,
}

fn pin(value: &str) -> Result<()> {
	if !crate::mcp::rea_provider::is_sha256(value) || value.bytes().all(|x| x == b'0') {
		bail!("terminal custody requires a complete nonzero SHA256 identity");
	}
	Ok(())
}

fn absolute(value: &str) -> Result<()> {
	if !crate::mcp::rea_provider::absolute_normal_path(value) || value == "/" {
		bail!("terminal custody requires a canonical absolute operator locator");
	}
	Ok(())
}

fn permitted(host: &HostConfig, path: &str, mutable_worker: &str) -> Result<()> {
	absolute(path)?;
	if !host
		.allowed_read_path_prefixes
		.iter()
		.any(|root| Path::new(path).starts_with(root))
		|| host
			.protected_path_prefixes
			.iter()
			.any(|root| Path::new(path).starts_with(root))
		|| Path::new(path).starts_with(mutable_worker)
	{
		bail!("terminal custody input is outside the immutable operator read policy");
	}
	Ok(())
}

impl OperatorProfile {
	pub(crate) fn validate(&self, config: &RuntimeConfig) -> Result<()> {
		validate_manager_observation_transport(
			self.profile.manager_scope(),
			super::ssh::observation_pool_requested(),
		)?;
		if let Some(worker) = &config.hia_native_read {
			self.profile
				.validate_version(ReleaseVersion::NativeReadV2)?;
			super::hia_native_read_release::validate_config(config)?;
			pin(&self.manifest_sha256)?;
			return permitted(
				config.host(&worker.host)?,
				&self.manifest,
				&worker.state_root,
			);
		}
		self.profile.validate_version(ReleaseVersion::LegacyV1)?;
		let worker = config
			.hia_worker
			.as_ref()
			.context("terminal custody requires a selected Worker")?;
		let host = config.host(&worker.host)?;
		if host.platform != Platform::Linux
			|| host.execution_mode != ExecutionMode::Operator
			|| worker.worker_release_manifest.is_none()
			|| worker.worker_release_sha256.is_none()
			|| worker.worker_release_ledger_config.is_none()
			|| worker.worker_release_ledger_sha256.is_none()
		{
			bail!(
				"terminal custody requires the immutable Linux operator Worker and original ledger"
			);
		}
		pin(&self.manifest_sha256)?;
		permitted(host, &self.manifest, &worker.state_root)
	}
}

impl Capture {
	pub(crate) fn configuration(&self) -> Result<Manifest> {
		self.configuration_for(ReleaseVersion::LegacyV1)
	}

	pub(crate) fn configuration_for(&self, version: ReleaseVersion) -> Result<Manifest> {
		self.selection.profile.validate_version(version)?;
		absolute(&self.selection.manifest)?;
		pin(&self.selection.manifest_sha256)?;
		if self.manifest_json.is_empty()
			|| self.manifest_json.len() > 65536
			|| sha256(self.manifest_json.as_bytes()) != self.selection.manifest_sha256
		{
			bail!("complete original terminal manifest capture differs");
		}
		let value: Manifest = serde_json::from_str(&self.manifest_json)
			.context("invalid closed original terminal manifest")?;
		if canonical_lf(&serde_json::to_value(&value)?)? != self.manifest_json.as_bytes()
			|| value.schema != value.profile.manifest_schema()
			|| value.profile != self.selection.profile
			|| value.compiler_sha256 != value.profile.compiler_image_sha256()
			|| value.policy_source.sha256 != value.profile.policy_source_sha256()
			|| value.compiler_input.sha256 != value.profile.policy_source_sha256()
			|| value.policy_image.sha256 != value.profile.policy_image_sha256()
			|| value.cold_qualified
			|| value.whole_stack_closure
			|| value.manager_installation.is_some() != value.profile.requires_installed_gateway()
		{
			bail!("terminal manifest is outside the explicitly qualified development profile");
		}
		let mut paths = BTreeSet::new();
		for row in [
			&value.policy_source,
			&value.policy_image,
			&value.compiler_input,
			&value.compiler_output,
			&value.compiler_receipt,
		]
		.into_iter()
		.chain(value.manager_installation.as_ref())
		{
			absolute(&row.path)?;
			pin(&row.sha256)?;
			if !paths.insert(row.path.as_str()) || row.path == self.selection.manifest {
				bail!("terminal manifest members must be distinct immutable files");
			}
		}
		Ok(value)
	}

	/// The frozen selection owns its identities; current host path policy still
	/// applies to observing the original keeper and journal after revocation.
	pub(crate) fn validate_admission_policy(
		&self,
		config: &RuntimeConfig,
		worker: &crate::mcp::hia_provider::HiaWorkerProfile,
		ledger: &super::hia_release_ledger::LedgerCapture,
	) -> Result<()> {
		let host = config.host(&worker.host)?;
		self.validate_policy(
			host,
			&worker.state_root,
			&ledger.configuration()?.journal_root,
			ReleaseVersion::LegacyV1,
		)
	}

	pub(crate) fn validate_native_read_admission_policy(
		&self,
		config: &RuntimeConfig,
		worker: &crate::mcp::hia_native_read_contract::NativeReadProfile,
		ledger: &super::hia_release_ledger::LedgerCapture,
	) -> Result<()> {
		self.validate_policy(
			config.host(&worker.host)?,
			&worker.state_root,
			&ledger
				.configuration_native_read_for_selection(&worker.selection)?
				.journal_root,
			ReleaseVersion::NativeReadV2,
		)
	}

	fn validate_policy(
		&self,
		host: &HostConfig,
		state_root: &str,
		journal: &str,
		version: ReleaseVersion,
	) -> Result<()> {
		if host.platform != Platform::Linux || host.execution_mode != ExecutionMode::Operator {
			bail!("original terminal custody host lane differs");
		}
		let value = self.configuration_for(version)?;
		for path in [
			&self.selection.manifest,
			&value.policy_source.path,
			&value.policy_image.path,
			&value.compiler_input.path,
			&value.compiler_output.path,
			&value.compiler_receipt.path,
		]
		.into_iter()
		.chain(value.manager_installation.iter().map(|row| &row.path))
		{
			permitted(host, path, state_root)?;
			if Path::new(path).starts_with(journal) {
				bail!("terminal immutable input overlaps its mutable original release journal");
			}
		}
		Ok(())
	}
}

pub(crate) async fn capture(
	config: &RuntimeConfig,
	ledger: &super::hia_release_ledger::LedgerCapture,
) -> Result<Option<Capture>> {
	let Some(selection) = config.hia_worker_terminal.as_ref() else {
		return Ok(None);
	};
	selection.validate(config)?;
	let worker = config
		.hia_worker
		.as_ref()
		.context("selected Worker is unavailable")?;
	let host = config.host(&worker.host)?;
	#[derive(Deserialize)]
	#[serde(deny_unknown_fields)]
	struct Captured {
		config_json: String,
	}
	let response: Captured = super::ssh::run_python_json(
		host,
		CAPTURE_SOURCE,
		&serde_json::json!({"operation":"capture_config",
            "path":selection.manifest,"sha256":selection.manifest_sha256}),
		Duration::from_secs(worker.timeout_seconds.min(15)),
	)
	.await?;
	let result = Capture {
		selection: selection.clone(),
		manifest_json: response.config_json,
	};
	result.validate_admission_policy(config, worker, ledger)?;
	Ok(Some(result))
}

pub(crate) async fn capture_native_read(
	config: &RuntimeConfig,
	worker: &crate::mcp::hia_native_read_contract::NativeReadProfile,
	ledger: &super::hia_release_ledger::LedgerCapture,
) -> Result<Option<Capture>> {
	let Some(selection) = config.hia_worker_terminal.as_ref() else {
		return Ok(None);
	};
	selection.validate(config)?;
	#[derive(Deserialize)]
	#[serde(deny_unknown_fields)]
	struct Captured {
		config_json: String,
	}
	let response: Captured = super::ssh::run_isolated_python_json(
		config.host(&worker.host)?,
		CAPTURE_SOURCE,
		&serde_json::json!({"operation":"capture_config",
			"path":selection.manifest,"sha256":selection.manifest_sha256}),
		Duration::from_secs(worker.limits.wall_seconds.min(15)),
	)
	.await?;
	let result = Capture {
		selection: selection.clone(),
		manifest_json: response.config_json,
	};
	result.validate_native_read_admission_policy(config, worker, ledger)?;
	Ok(Some(result))
}

pub(crate) fn source_bundle() -> serde_json::Value {
	serde_json::json!({
		"protocol":include_str!("../../../hia/authoring/worker_terminal_failure_v1/protocol.py"),
		"native":include_str!("hia_worker_terminal_native.py"),
		"custody":include_str!("hia_worker_terminal_custody.py"),
		"terminal":include_str!("hia_release_terminal.py"),
		"capture":include_str!("hia_release_ledger_transport.py"),
		"directory":super::jobs::PRIVATE_DIRECTORY_CODE,
	})
}

pub(crate) fn source_bundle_for(terminal: &Capture) -> Result<serde_json::Value> {
	if terminal.selection.profile.is_legacy_terminal() {
		return legacy_terminal::source_bundle();
	}
	if terminal.selection.profile.is_legacy_success() {
		return legacy_success::source_bundle();
	}
	if terminal.selection.profile
		== Profile::SameBootNativeReadSystemManagerInstalledGatewaySuccessV1
	{
		return installed_success::source_bundle();
	}
	if terminal.selection.profile.is_native_read_success() {
		return Ok(success::source_bundle());
	}
	let mut sources = source_bundle();
	if terminal.selection.profile.manager_scope().is_some() {
		sources["manager"] = serde_json::json!(include_str!("hia_worker_system_manager.py"));
		sources["custody"] = serde_json::json!(format!(
			"{}\n{}",
			include_str!("hia_worker_terminal_custody.py"),
			include_str!("hia_worker_system_manager_custody.py")
		));
	}
	Ok(sources)
}

pub(crate) fn source_bundle_for_version(
	terminal: &Capture,
	version: ReleaseVersion,
) -> Result<serde_json::Value> {
	terminal.selection.profile.validate_version(version)?;
	if terminal.selection.profile.is_native_read_success() {
		return source_bundle_for(terminal);
	}
	let mut sources = source_bundle_for(terminal)?;
	if version == ReleaseVersion::NativeReadV2 {
		sources["capture"] = serde_json::json!(super::hia_native_read_sources::ledger_transport()?);
		sources["terminal"] =
			serde_json::json!(super::hia_native_read_sources::release_terminal()?);
		sources["custody"] = serde_json::json!(super::hia_native_read_sources::custody(
			terminal.selection.profile.manager_scope().is_some()
		)?);
	}
	Ok(sources)
}

pub(crate) fn manager_launch_code(source: &str) -> Result<String> {
	manager_code_argument(format!(
		"import types\n_hia_system_manager=types.ModuleType('_hia_system_manager')\nexec(compile({},'<compiled-runtime:system-manager>','exec',dont_inherit=True,optimize=0),_hia_system_manager.__dict__)\n_hia_system_manager.SOURCE_SHA256={}\nexec(compile(_hia_system_manager.launch_source({}),'<compiled-runtime:system-manager-start>','exec',dont_inherit=True,optimize=0),globals())\n",
		serde_json::to_string(include_str!("hia_worker_system_manager.py"))?,
		serde_json::to_string(&sha256(include_bytes!("hia_worker_system_manager.py")))?,
		serde_json::to_string(source)?
	))
}

pub(crate) fn manager_observation_code(source: &str, kind: &str) -> Result<String> {
	manager_code_argument(format!(
		"if _original_query.get('manager_scope') is None:\n    if _bound_request.get('manager_scope') is not None:\n        raise SystemExit('original manager scope is missing')\n    exec(compile({},'<compiled-runtime:original-observation>','exec',dont_inherit=True,optimize=0),globals())\nelse:\n    import types\n    _hia_system_manager=types.ModuleType('_hia_system_manager')\n    exec(compile({},'<compiled-runtime:system-manager>','exec',dont_inherit=True,optimize=0),_hia_system_manager.__dict__)\n    _hia_system_manager.SOURCE_SHA256={}\n    _hia_system_manager.validate_observation(_original_query,_bound_request)\n    exec(compile(_hia_system_manager.observation_source({},{}),'<compiled-runtime:system-manager-observation>','exec',dont_inherit=True,optimize=0),globals())\n",
		serde_json::to_string(source)?,
		serde_json::to_string(include_str!("hia_worker_system_manager.py"))?,
		serde_json::to_string(&sha256(include_bytes!("hia_worker_system_manager.py")))?,
		serde_json::to_string(source)?,
		serde_json::to_string(kind)?
	))
}

fn success_manager_source(scope: ManagerScope) -> Result<Option<String>> {
	match scope {
		ManagerScope::SystemManagerOwnedParentSuccessSudoNV1 => Ok(Some(
			include_str!("hia_native_read_success_manager.py").to_owned(),
		)),
		ManagerScope::SystemManagerInstalledGatewayLegacyTerminalV1 => {
			legacy_terminal::manager_source().map(Some)
		}
		ManagerScope::SystemManagerInstalledGatewayLegacySuccessV1 => {
			legacy_success::manager_source().map(Some)
		}
		ManagerScope::SystemManagerInstalledGatewaySuccessV1 => {
			installed_success::manager_source().map(Some)
		}
		_ => Ok(None),
	}
}

pub(crate) fn manager_launch_code_for(source: &str, scope: ManagerScope) -> Result<String> {
	let Some(manager) = success_manager_source(scope)? else {
		return manager_launch_code(source);
	};
	let legacy = scope == ManagerScope::SystemManagerInstalledGatewayLegacySuccessV1;
	let terminal = scope == ManagerScope::SystemManagerInstalledGatewayLegacyTerminalV1;
	let projected = if terminal {
		Some(legacy_terminal::start_code(source)?)
	} else {
		legacy
			.then(|| legacy_success::start_code(source))
			.transpose()?
	};
	let source = projected.as_deref().unwrap_or(source);
	let expected = if terminal {
		legacy_terminal::START_SHA256
	} else if legacy {
		legacy_success::START_SHA256
	} else {
		success::START_SHA256
	};
	if sha256(source.as_bytes()) != expected {
		bail!("success manager requires the complete original native Read launcher");
	}
	manager_code_argument(format!(
		"import types\n_hia_system_manager=types.ModuleType('_hia_system_manager')\nexec(compile({},'<compiled-runtime:success-system-manager>','exec',dont_inherit=True,optimize=0),_hia_system_manager.__dict__)\n_hia_system_manager.SOURCE_SHA256={}\nexec(compile(_hia_system_manager.launch_source({}),'<compiled-runtime:success-system-manager-start>','exec',dont_inherit=True,optimize=0),globals())\n",
		serde_json::to_string(&manager)?,
		serde_json::to_string(&sha256(manager.as_bytes()))?,
		serde_json::to_string(source)?
	))
}

pub(crate) fn manager_observation_code_for(
	source: &str,
	kind: &str,
	scope: ManagerScope,
) -> Result<String> {
	let Some(manager) = success_manager_source(scope)? else {
		return manager_observation_code(source, kind);
	};
	if !matches!(kind, "status" | "read" | "cancel") {
		bail!("unsupported original success-manager observation");
	}
	manager_code_argument(format!(
		"if _original_query.get('manager_scope')!={} or _bound_request.get('manager_scope')!={}:\n    raise SystemExit('original native Read success-manager scope differs')\nimport types\n_hia_system_manager=types.ModuleType('_hia_system_manager')\nexec(compile({},'<compiled-runtime:success-system-manager>','exec',dont_inherit=True,optimize=0),_hia_system_manager.__dict__)\n_hia_system_manager.SOURCE_SHA256={}\n_hia_system_manager.validate_observation(_original_query,_bound_request)\nexec(compile(_hia_system_manager.observation_source({},{}),'<compiled-runtime:success-system-manager-observation>','exec',dont_inherit=True,optimize=0),globals())\n",
		serde_json::to_string(scope.as_str())?,
		serde_json::to_string(scope.as_str())?,
		serde_json::to_string(&manager)?,
		serde_json::to_string(&sha256(manager.as_bytes()))?,
		serde_json::to_string(source)?,
		serde_json::to_string(kind)?
	))
}

fn manager_code_argument(source: String) -> Result<String> {
	use std::fmt::Write as _;
	use std::io::Write;

	// These are compiled-in source bytes, never an executable or property from
	// a tool request. Keep the full original helper under Linux's argv bound.
	if source.len() > 1 << 20 {
		bail!("compiled system-manager helper exceeds its source bound");
	}
	let mut encoder = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::best());
	encoder.write_all(source.as_bytes())?;
	let mut encoded = String::new();
	for byte in encoder.finish()? {
		write!(&mut encoded, "{byte:02x}")?;
	}
	let argument = format!(
		"import zlib\nexec(compile(zlib.decompress(bytes.fromhex({})), '<compiled-runtime:system-manager-expansion>', 'exec', dont_inherit=True, optimize=0), globals())\n",
		serde_json::to_string(&encoded)?
	);
	if argument.len() >= 64 * 1024 {
		bail!("compiled system-manager argument exceeds its fixed transport bound");
	}
	Ok(argument)
}

pub(super) fn envelope(
	owner: &impl OriginalReleaseOwner,
	bindings: &super::hia_release_terminal::Bindings,
) -> Result<serde_json::Value> {
	let terminal = owner
		.terminal()
		.context("original terminal selection is absent")?;
	terminal.configuration_for(owner.version())?;
	let seconds = owner
		.params()
		.timeout_seconds
		.context("original terminal Worker requires a finite process lifetime")?;
	if !(1..=86340).contains(&seconds) {
		bail!("original terminal Worker lifetime exceeds the bounded development profile");
	}
	Ok(serde_json::json!({
		"schema":terminal.selection.profile.request_schema(),"bindings":bindings,"ledger":owner.ledger(),"terminal":terminal,
		"timeout_seconds":owner.helper_timeout_seconds(),
		"custody_seconds":seconds+60,
	}))
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Receipt {
	schema: String,
	status: String,
	bindings: super::hia_release_terminal::Bindings,
	changed: bool,
	sequence: u64,
	phase: u64,
	retained_lease: super::hia_release_ledger::RetainedLease,
	state_sha256: String,
	proof_json: String,
	proof_sha256: String,
	terminal_decision: serde_json::Value,
	query_sha256: String,
	config_sha256: String,
	ledger_source_sha256: String,
	ledger_image_sha256: String,
	module_sha256: std::collections::BTreeMap<String, String>,
	native_terminal_policy: bool,
	native_ledger_policy: bool,
	captured_sources_rechecked: bool,
	pending_intent: bool,
	automatic_recovery: bool,
	process_launch_authorized: bool,
	unit_cleanup_authorized: bool,
	installed_release_deletion_authorized: bool,
	business_effect_success_claimed: bool,
	cross_boot_qualified: bool,
	observer_restart_qualified: bool,
	cold_qualified: bool,
	whole_stack_closure: bool,
	#[serde(default)]
	manager_scope: Option<ManagerScope>,
	#[serde(default)]
	owned_parent_cleanup: Option<serde_json::Value>,
}

pub(super) async fn invoke(
	owner: &impl OriginalReleaseOwner,
	bindings: &super::hia_release_terminal::Bindings,
	host: &HostConfig,
	deadline: tokio::time::Instant,
) -> Result<(String, u64, bool)> {
	let q = envelope(owner, bindings)?;
	// The recovery client can only contact the original live keeper. It has
	// no constructor, cgroup re-acquisition or launch operation on this path.
	// Carry the compiled closure on stdin. An inline SSH/Python argument can
	// exceed the kernel per-argument limit even when the request is bounded.
	let code = "import json,sys,time\nsys.dont_write_bytecode=True\nx=json.load(sys.stdin)\nSOURCES=x['sources']\nexec(compile(SOURCES['custody'],'<compiled-runtime:custody>','exec',dont_inherit=True,optimize=0),globals())\nsetup(SOURCES)\nq=x['query']\nresult=contact(q,'consume',time.monotonic()+q['timeout_seconds'])\nprint(json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')))\n";
	let terminal = owner
		.terminal()
		.context("original terminal selection is absent")?;
	let transport = serde_json::json!({"sources": source_bundle_for_version(terminal, owner.version())?, "query": q});
	let profile = terminal.selection.profile;
	let remaining = deadline
		.checked_duration_since(tokio::time::Instant::now())
		.context("original custody deadline expired")?;
	let output: serde_json::Value =
		super::ssh::run_isolated_python_json(host, code, &transport, remaining).await?;
	if tokio::time::Instant::now() >= deadline {
		bail!("original custody acknowledgement deadline expired");
	}
	let r: Receipt = serde_json::from_value(output)?;
	let config = owner.ledger_configuration()?;
	let modules: std::collections::BTreeMap<_, _> = config
		.modules
		.iter()
		.map(|(name, row)| (name.clone(), row.sha256.clone()))
		.collect();
	let query_sha256 = sha256(&canonical_lf(&q)?);
	if r.schema != profile.result_schema()
		|| r.status != "RELEASED"
		|| &r.bindings != bindings
		|| r.sequence < 3
		|| !matches!(r.phase, 1 | 2)
		|| r.retained_lease.lease != bindings.lease_sha256
		|| r.retained_lease.body != bindings.request_digest
		|| r.retained_lease.job != bindings.job_sha256
		|| r.retained_lease.state != 3
		|| r.retained_lease.receipt != r.proof_sha256
		|| r.query_sha256 != query_sha256
		|| r.config_sha256 != owner.ledger().config_sha256
		|| r.ledger_source_sha256 != config.policy_source.sha256
		|| r.ledger_image_sha256 != config.policy_image.sha256
		|| r.module_sha256 != modules
		|| !r.native_terminal_policy
		|| !r.native_ledger_policy
		|| !r.captured_sources_rechecked
		|| r.pending_intent
		|| r.automatic_recovery
		|| r.process_launch_authorized
		|| r.unit_cleanup_authorized
		|| r.installed_release_deletion_authorized
		|| r.business_effect_success_claimed
		|| r.cross_boot_qualified
		|| r.observer_restart_qualified
		|| r.cold_qualified
		|| r.whole_stack_closure
		|| r.manager_scope != owner.manager_scope()
	{
		bail!("original native terminal receipt differs from its frozen owner");
	}
	pin(&r.state_sha256)?;
	pin(&r.proof_sha256)?;
	if r.proof_json.len() > 32768 || sha256(r.proof_json.as_bytes()) != r.proof_sha256 {
		bail!("complete original custody proof bytes differ");
	}
	let proof: serde_json::Value = serde_json::from_str(&r.proof_json)?;
	if canonical_lf(&proof)? != r.proof_json.as_bytes()
		|| proof["schema"] != profile.proof_schema()
		|| proof["bindings"] != serde_json::to_value(bindings)?
		|| proof["query_sha256"] != query_sha256
		|| proof["config_sha256"] != owner.ledger().config_sha256
		|| proof["terminal_source_sha256"] != profile.policy_source_sha256()
		|| proof["terminal_image_sha256"] != profile.policy_image_sha256()
		|| r.terminal_decision["version"] != 1
		|| r.terminal_decision["status"] != 0
		|| r.terminal_decision["action"] != 2
		|| r.terminal_decision["operation"] != 2
		|| !profile.accepts_outcome(r.terminal_decision["outcome"].as_u64())
		|| r.terminal_decision["authority_flags"] != serde_json::json!([0, 0])
		|| r.terminal_decision["policy_source_sha256"] != profile.policy_source_sha256()
		|| r.terminal_decision["request_digest"] != bindings.request_digest
		|| r.terminal_decision["lease_sha256"] != bindings.lease_sha256
	{
		bail!("original custody proof or native decision has another owner");
	}
	if owner.manager_scope().is_some() {
		let cleanup = r
			.owned_parent_cleanup
			.as_ref()
			.context("original parent cleanup is missing")?;
		if proof["manager_scope"] != serde_json::to_value(owner.manager_scope())?
			|| proof["owned_parent_cleanup"] != *cleanup
			|| cleanup["schema"] != "hepta.hia.worker-owned-parent-cleanup.v1"
			|| cleanup["manager_scope"] != serde_json::to_value(owner.manager_scope())?
			|| cleanup["cleanup_complete"] != true
			|| cleanup["cleanup_errors"] != serde_json::json!([])
			|| cleanup["terminal_zero"]
				.as_array()
				.is_none_or(|values| values.len() != 2)
			|| cleanup["removed"]["kernel"]["state"] != "removed_original_kernel_object"
		{
			bail!("original owned parent cleanup is incomplete or differs");
		}
	} else if r.owned_parent_cleanup.is_some() {
		bail!("old terminal owner cannot adopt a manager cleanup profile");
	}
	Ok((r.proof_sha256, r.sequence, r.changed))
}

#[cfg(test)]
#[path = "hia_release_terminal_profile_tests.rs"]
mod tests;
