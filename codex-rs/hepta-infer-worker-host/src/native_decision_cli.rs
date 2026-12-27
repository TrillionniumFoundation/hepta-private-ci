//! An explicit owner operation, separate from the native provider invocation.

use codex_hepta_infer_worker_host::NativeCaptureDecisionOperationV1;

use super::PathBuf;
use super::Result;

#[derive(Debug, Eq, PartialEq)]
pub(crate) struct NativeDecisionCliOptions {
    pub operation: NativeCaptureDecisionOperationV1,
    pub config: PathBuf,
    pub digest: String,
}

pub(super) fn parse(mut args: impl Iterator<Item = String>) -> Result<NativeDecisionCliOptions> {
    let mut operation = None;
    let mut config = None;
    let mut digest = None;
    while let Some(flag) = args.next() {
        let value = args
            .next()
            .ok_or("capture-decision missing argument value")?;
        match flag.as_str() {
            "--operation" if operation.is_none() => {
                operation = Some(match value.as_str() {
                    "admit" => NativeCaptureDecisionOperationV1::Admit,
                    "history" => NativeCaptureDecisionOperationV1::History,
                    _ => return Err("capture-decision operation must be admit or history".into()),
                })
            }
            "--config" if config.is_none() => config = Some(PathBuf::from(value)),
            "--config-digest" if digest.is_none() => digest = Some(value),
            _ => {
                return Err(
                    format!("capture-decision unknown or duplicate argument: {flag}").into(),
                );
            }
        }
    }
    let config = config.ok_or("capture-decision --config is required")?;
    if !config.is_absolute() {
        return Err("capture-decision config must be absolute".into());
    }
    Ok(NativeDecisionCliOptions {
        operation: operation.ok_or("capture-decision --operation is required")?,
        config,
        digest: digest.ok_or("capture-decision --config-digest is required")?,
    })
}
