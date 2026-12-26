//! Explicit process-owned startup inputs. No trust is read from a Cell file.
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::path::PathBuf;

use codex_hepta_types::Digest32;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum HostFormat {
    OwnerV1,
    OwnerV2,
    CellV2,
}

#[derive(Debug, PartialEq, Eq)]
pub(super) struct AuthBusInputs {
    pub(super) trust: PathBuf,
    pub(super) checkpoint: PathBuf,
}

#[derive(Debug, PartialEq, Eq)]
pub(super) struct StartupInputs {
    pub(super) host_format: HostFormat,
    pub(super) host_config: PathBuf,
    pub(super) host_config_sha256: Digest32,
    pub(super) recovery_frontier: PathBuf,
    pub(super) recovery_trust: PathBuf,
    pub(super) authbus: Option<AuthBusInputs>,
    pub(super) evidence_trust: Option<PathBuf>,
    pub(super) objective_profile: Option<PathBuf>,
}

impl StartupInputs {
    pub(super) fn parse(arguments: impl Iterator<Item = OsString>) -> anyhow::Result<Self> {
        let mut arguments = arguments;
        let mut values = BTreeMap::new();
        while let Some(flag) = arguments.next() {
            let name = flag
                .to_str()
                .ok_or_else(|| anyhow::anyhow!("neural Agentd argument names must be UTF-8"))?;
            anyhow::ensure!(
                matches!(
                    name,
                    "--host-format"
                        | "--host-config"
                        | "--host-config-sha256"
                        | "--evidence-recovery-frontier-file"
                        | "--evidence-recovery-frontier-trust-file"
                        | "--authbus-trust-file"
                        | "--authbus-checkpoint-file"
                        | "--evidence-trust-file"
                        | "--objective-profile-file"
                ),
                "unknown neural Agentd argument {flag:?}; finite Root Notes and other profiles are not accepted"
            );
            let value = arguments
                .next()
                .ok_or_else(|| anyhow::anyhow!("{name} requires a value"))?;
            anyhow::ensure!(!value.is_empty(), "{name} requires a nonempty value");
            anyhow::ensure!(
                values.insert(name.to_owned(), value).is_none(),
                "unknown or duplicate neural host flag: duplicate {name}"
            );
        }
        let selected_format = values.remove("--host-format");
        let host_format = match selected_format.as_deref().and_then(std::ffi::OsStr::to_str) {
            None if selected_format.is_none() => HostFormat::OwnerV1,
            Some("owner-v1") => HostFormat::OwnerV1,
            Some("owner-v2") => HostFormat::OwnerV2,
            Some("cell-v2") => HostFormat::CellV2,
            _ => anyhow::bail!(
                "unsupported neural host format; --host-format must be owner-v1, owner-v2 or cell-v2"
            ),
        };
        let host_config = absolute(take(&mut values, "--host-config")?, "--host-config")?;
        let digest = take(&mut values, "--host-config-sha256")?;
        let host_config_sha256 = digest
            .to_str()
            .ok_or_else(|| anyhow::anyhow!("host config digest must be UTF-8"))?
            .parse::<Digest32>()
            .map_err(anyhow::Error::msg)?;
        anyhow::ensure!(
            !host_config_sha256.is_zero(),
            "host config digest must be nonzero"
        );
        anyhow::ensure!(
            values.contains_key("--evidence-recovery-frontier-file")
                && values.contains_key("--evidence-recovery-frontier-trust-file"),
            "both evidence recovery frontier and signer trust are required before neural Agentd startup"
        );
        let recovery_frontier = absolute(
            take(&mut values, "--evidence-recovery-frontier-file")?,
            "--evidence-recovery-frontier-file",
        )?;
        let recovery_trust = absolute(
            take(&mut values, "--evidence-recovery-frontier-trust-file")?,
            "--evidence-recovery-frontier-trust-file",
        )?;
        let authbus = match (
            values.remove("--authbus-trust-file"),
            values.remove("--authbus-checkpoint-file"),
        ) {
            (None, None) => None,
            (Some(trust), Some(checkpoint)) => Some(AuthBusInputs {
                trust: absolute(trust, "--authbus-trust-file")?,
                checkpoint: absolute(checkpoint, "--authbus-checkpoint-file")?,
            }),
            _ => anyhow::bail!(
                "--authbus-trust-file and --authbus-checkpoint-file must be configured together"
            ),
        };
        let evidence_trust = values
            .remove("--evidence-trust-file")
            .map(|path| absolute(path, "--evidence-trust-file"))
            .transpose()?;
        let objective_profile = values
            .remove("--objective-profile-file")
            .map(|path| absolute(path, "--objective-profile-file"))
            .transpose()?;
        anyhow::ensure!(
            objective_profile.is_none() || authbus.is_some(),
            "objective profile requires explicit AuthBus trust configuration"
        );
        Ok(Self {
            host_format,
            host_config,
            host_config_sha256,
            recovery_frontier,
            recovery_trust,
            authbus,
            evidence_trust,
            objective_profile,
        })
    }
}

fn take(values: &mut BTreeMap<String, OsString>, name: &str) -> anyhow::Result<OsString> {
    values
        .remove(name)
        .ok_or_else(|| anyhow::anyhow!("missing {name}"))
}

fn absolute(value: OsString, name: &str) -> anyhow::Result<PathBuf> {
    let path = PathBuf::from(value);
    anyhow::ensure!(path.is_absolute(), "{name} requires an absolute path");
    Ok(path)
}

#[cfg(test)]
#[path = "smollm_cognitive_daemon_args_tests.rs"]
mod tests;
