//! Explicit provider selection for the isolated lifecycle owner.
//! Local mode creates configuration only; it does not pull, load, or query a model.

use std::collections::BTreeMap;
use std::ffi::OsString;
use std::path::Path;
use std::path::PathBuf;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use serde_json::Value;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;

use super::read_config;
use super::validate_directory;

const LOCAL_PROVIDER: &str = "hepta_local_ollama";
const LOCAL_BASE_URL: &str = "http://127.0.0.1:11434/v1";

pub(super) enum ProviderMode {
    Borrowed {
        provider_home: PathBuf,
        agent_config: PathBuf,
    },
    LocalOllama {
        model: String,
        context_tokens: u32,
        idle_timeout_ms: u64,
    },
}

impl ProviderMode {
    pub(super) fn from_flags(values: &mut BTreeMap<String, OsString>) -> Result<Self> {
        let model = values.remove("--local-ollama-model");
        let context = values.remove("--local-context-tokens");
        let idle = values.remove("--local-idle-timeout-ms");
        let home = values.remove("--borrowed-provider-auth-store");
        let config = values.remove("--agent-config");
        ensure!(values.is_empty(), "unconsumed launcher argument");
        if let Some(model) = model {
            ensure!(
                home.is_none() && config.is_none(),
                "local Ollama and borrowed provider configuration are mutually exclusive"
            );
            let model = model
                .into_string()
                .map_err(|_| anyhow::anyhow!("local model is not UTF-8"))?;
            let context_tokens = parse_number(context, "--local-context-tokens")?;
            let idle_timeout_ms = parse_number(idle, "--local-idle-timeout-ms")?;
            validate_local(&model, context_tokens, idle_timeout_ms)?;
            Ok(Self::LocalOllama {
                model,
                context_tokens,
                idle_timeout_ms,
            })
        } else {
            ensure!(
                context.is_none() && idle.is_none(),
                "local limits require --local-ollama-model"
            );
            Ok(Self::Borrowed {
                provider_home: home
                    .context("--borrowed-provider-auth-store is required")?
                    .into(),
                agent_config: config.context("--agent-config is required")?.into(),
            })
        }
    }

    pub(super) fn agentd_arguments(&self) -> Vec<OsString> {
        match self {
            Self::Borrowed { provider_home, .. } => vec![
                "--borrowed-provider-auth-store".into(),
                provider_home.as_os_str().to_owned(),
            ],
            Self::LocalOllama { .. } => Vec::new(),
        }
    }

    pub(super) fn borrowed_home(&self) -> Option<&Path> {
        match self {
            Self::Borrowed { provider_home, .. } => Some(provider_home),
            Self::LocalOllama { .. } => None,
        }
    }

    pub(super) fn config(&self, task_root: &Path) -> Result<(Vec<u8>, String)> {
        match self {
            Self::Borrowed {
                provider_home,
                agent_config,
            } => {
                validate_directory(provider_home, /*private*/ false)?;
                ensure!(
                    !task_root.starts_with(provider_home) && !provider_home.starts_with(task_root),
                    "task and provider roots overlap"
                );
                read_config(agent_config)
            }
            Self::LocalOllama {
                model,
                context_tokens,
                idle_timeout_ms,
            } => {
                validate_local(model, *context_tokens, *idle_timeout_ms)?;
                // The restricted ASCII model name is also a valid TOML basic string.
                // The client context budget is not an Ollama num_ctx/num_predict setting.
                let model = serde_json::to_string(model)?;
                let compact = context_tokens * 3 / 4;
                let config = format!(
                    "model = {model}\n\
                     model_provider = \"{LOCAL_PROVIDER}\"\n\
                     model_context_window = {context_tokens}\n\
                     model_auto_compact_token_limit = {compact}\n\
                     approval_policy = \"never\"\n\
                     sandbox_mode = \"read-only\"\n\
                     cli_auth_credentials_store = \"file\"\n\n\
                     [model_providers.{LOCAL_PROVIDER}]\n\
                     name = \"Isolated local Ollama\"\n\
                     base_url = \"{LOCAL_BASE_URL}\"\n\
                     wire_api = \"responses\"\n\
                     requires_openai_auth = false\n\
                     supports_websockets = false\n\
                     request_max_retries = 0\n\
                     stream_max_retries = 0\n\
                     stream_idle_timeout_ms = {idle_timeout_ms}\n"
                )
                .into_bytes();
                let digest = format!("{:x}", Sha256::digest(&config));
                Ok((config, digest))
            }
        }
    }

    pub(super) fn receipt(&self) -> Value {
        match self {
            Self::Borrowed { .. } => json!({"mode":"borrowed-provider-auth-store-v1"}),
            Self::LocalOllama {
                model,
                context_tokens,
                idle_timeout_ms,
            } => json!({
                "mode":"isolated-local-ollama-responses-v1",
                "model":model,
                "model_provider":LOCAL_PROVIDER,
                "base_url":LOCAL_BASE_URL,
                "wire_api":"responses",
                "borrowed_auth_store":false,
                "requires_openai_auth":false,
                "client_context_tokens":context_tokens,
                "stream_idle_timeout_ms":idle_timeout_ms,
                "request_max_retries":0,
                "stream_max_retries":0,
                "model_pull_performed":false,
                "model_identity_verified":false,
                "server_context_or_output_limit_enforced":false,
                "final_answer_phase_verified":false,
            }),
        }
    }
}

fn parse_number<T: std::str::FromStr>(value: Option<OsString>, flag: &str) -> Result<T> {
    value
        .with_context(|| format!("{flag} is required"))?
        .into_string()
        .map_err(|_| anyhow::anyhow!("local numeric limit is not UTF-8"))?
        .parse()
        .map_err(|_| anyhow::anyhow!("local numeric limit is invalid"))
}

fn validate_local(model: &str, context_tokens: u32, idle_timeout_ms: u64) -> Result<()> {
    let mut parts = model.split(':');
    let name = parts.next().unwrap_or_default();
    let tag = parts.next();
    let valid_part = |part: &str| {
        part.as_bytes()
            .first()
            .is_some_and(u8::is_ascii_alphanumeric)
            && part
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-' | b'.'))
    };
    ensure!(
        model.len() <= 128
            && valid_part(name)
            && tag.is_none_or(valid_part)
            && parts.next().is_none(),
        "local model must be a bounded model[:tag] name, without paths or URLs"
    );
    ensure!(
        (1024..=32_768).contains(&context_tokens),
        "local client context budget must be 1024..32768 tokens"
    );
    ensure!(
        (1000..=300_000).contains(&idle_timeout_ms),
        "local stream idle timeout must be 1000..300000 milliseconds"
    );
    Ok(())
}
