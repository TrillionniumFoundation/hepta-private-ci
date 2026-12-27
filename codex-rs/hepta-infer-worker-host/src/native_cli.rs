//! Parse the native executable's complete invocation before opening owner state
//! or waiting for stdin. Runtime contracts remain validated by their owners.

use std::error::Error as StdError;
use std::path::PathBuf;

use codex_hepta_infer_worker_host::native_app_server::NativeContextDelivery;

type Result<T> = std::result::Result<T, Box<dyn StdError + Send + Sync>>;

#[derive(Debug, Eq, PartialEq)]
pub(super) enum Invocation {
    Help,
    Decision(Box<decision::NativeDecisionCliOptions>),
    Run(Box<NativeCliOptions>),
}

#[path = "native_decision_cli.rs"]
mod decision;

#[derive(Debug, Eq, PartialEq)]
pub(super) struct NativeCliOptions {
    pub agentd_socket: PathBuf,
    pub agent_id: String,
    pub generation: u64,
    pub model: String,
    pub journal: PathBuf,
    pub request_id: String,
    pub maximum_in_flight: usize,
    pub context_query: Option<String>,
    pub context_delivery: NativeContextDelivery,
    pub final_use_authority_config: PathBuf,
    pub native_capture_config: Option<(PathBuf, String)>,
    pub observed_turn_output: Option<PathBuf>,
    pub capture_record_path: Option<PathBuf>,
    pub remember_dev_owner: bool,
    pub intelligence: Option<IntelligenceCliOptions>,
    pub output_generation: Option<OutputGenerationCliOptions>,
    pub timeout_ms: u64,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct IntelligenceCliOptions {
    pub run_id: String,
    pub expected_revision: u64,
    pub context_digest: String,
    pub envelope_digest: String,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct OutputGenerationCliOptions {
    pub profile: PathBuf,
    pub session_id: u64,
}

pub(super) fn parse(arguments: impl IntoIterator<Item = String>) -> Result<Invocation> {
    let mut arguments = arguments.into_iter().peekable();
    if arguments
        .peek()
        .is_some_and(|first| first == "capture-decision")
    {
        arguments.next();
        return decision::parse(arguments).map(|options| Invocation::Decision(Box::new(options)));
    }
    let mut socket = None;
    let mut agent_id = None;
    let mut generation = None;
    let mut model = None;
    let mut journal = None;
    let mut request_id = None;
    let mut maximum_in_flight = None;
    let mut context_query = None;
    let mut context_delivery = "attach".to_string();
    let mut final_use_authority_config = None;
    let mut native_capture_config = None;
    let mut native_capture_digest = None;
    let mut observed_turn_output = None;
    let mut capture_record_path = None;
    let mut remember_dev_owner = false;
    let mut intelligence_run_id = None;
    let mut intelligence_revision = None;
    let mut intelligence_context_digest = None;
    let mut intelligence_envelope_digest = None;
    let mut output_generation_profile = None;
    let mut output_generation_session_id = None;
    let mut native_profile_selected = false;
    let mut timeout_ms = 120_000_u64;
    let mut args = arguments;
    while let Some(flag) = args.next() {
        if flag == "--help" {
            return Ok(Invocation::Help);
        }
        if flag == "--remember-native-turn-with-dev-owner" {
            if remember_dev_owner {
                return Err("dev-owner persistence must be selected only once".into());
            }
            remember_dev_owner = true;
            continue;
        }
        let value = args.next().ok_or("missing argument value")?;
        match flag.as_str() {
            "--profile" if value == "native-app-server" => native_profile_selected = true,
            "--profile" => return Err(format!("unsupported worker profile: {value}").into()),
            "--agentd-socket" => socket = Some(PathBuf::from(value)),
            "--agent-id" => agent_id = Some(value),
            "--generation" => generation = Some(value.parse()?),
            "--model" => model = Some(value),
            "--journal" => journal = Some(PathBuf::from(value)),
            "--request-id" => request_id = Some(value),
            "--maximum-in-flight" => maximum_in_flight = Some(value.parse()?),
            "--context-query" => context_query = Some(value),
            "--context-delivery" => context_delivery = value,
            "--final-use-authority-config" => {
                final_use_authority_config = Some(PathBuf::from(value));
            }
            "--observed-turn-output" => {
                if observed_turn_output.is_some() {
                    return Err("--observed-turn-output must be supplied at most once".into());
                }
                let path = PathBuf::from(value);
                if !path.is_absolute() {
                    return Err("--observed-turn-output must be absolute".into());
                }
                observed_turn_output = Some(path);
            }
            "--capture-native-turn-record" => {
                if capture_record_path.replace(PathBuf::from(value)).is_some() {
                    return Err("capture record destination must be supplied only once".into());
                }
            }
            "--native-capture-config" => {
                if native_capture_config.is_some() {
                    return Err("duplicate --native-capture-config".into());
                }
                native_capture_config = Some(PathBuf::from(value));
            }
            "--native-capture-config-digest" => {
                if native_capture_digest.is_some() {
                    return Err("duplicate --native-capture-config-digest".into());
                }
                native_capture_digest = Some(value);
            }
            "--intelligence-run-id" => intelligence_run_id = Some(value),
            "--intelligence-revision" => intelligence_revision = Some(value.parse()?),
            "--intelligence-context-digest" => intelligence_context_digest = Some(value),
            "--intelligence-envelope-digest" => intelligence_envelope_digest = Some(value),
            "--output-generation-profile" => {
                if output_generation_profile.is_some() {
                    return Err("duplicate --output-generation-profile".into());
                }
                output_generation_profile = Some(PathBuf::from(value));
            }
            "--output-generation-session-id" => {
                if output_generation_session_id.is_some() {
                    return Err("duplicate --output-generation-session-id".into());
                }
                output_generation_session_id = Some(value.parse::<u64>()?);
            }
            "--timeout-ms" => timeout_ms = value.parse()?,
            _ => return Err(format!("unknown argument: {flag}").into()),
        }
    }
    if !native_profile_selected {
        return Err("--profile native-app-server must be selected explicitly".into());
    }
    if (capture_record_path.is_some() || remember_dev_owner)
        && (context_query.is_some()
            || intelligence_run_id.is_some()
            || intelligence_revision.is_some()
            || intelligence_context_digest.is_some()
            || intelligence_envelope_digest.is_some())
    {
        return Err(
            "native record export or persistence cannot inherit context or intelligence permission"
                .into(),
        );
    }
    if capture_record_path.is_some() && capture_record_path == observed_turn_output {
        return Err("native record and observed-turn output require distinct destinations".into());
    }
    let intelligence = match (
        intelligence_run_id,
        intelligence_revision,
        intelligence_context_digest,
        intelligence_envelope_digest,
    ) {
        (None, None, None, None) => None,
        (Some(run_id), Some(expected_revision), Some(context_digest), Some(envelope_digest)) => {
            Some(IntelligenceCliOptions {
                run_id,
                expected_revision,
                context_digest,
                envelope_digest,
            })
        }
        _ => return Err("all four --intelligence-* arguments must be supplied together".into()),
    };
    if intelligence.is_some() && context_query.is_some() {
        return Err(
            "optional context query with intelligence requires a combined owner final-use port"
                .into(),
        );
    }
    let context_delivery = validate_context_delivery(
        &context_delivery,
        context_query.as_deref(),
        intelligence.is_some(),
    )?;
    let output_generation = match (output_generation_profile, output_generation_session_id) {
        (None, None) => None,
        (Some(profile), Some(session_id)) if profile.is_absolute() && session_id != 0 => {
            if intelligence.is_some() || context_query.is_some() {
                return Err(
                    "output generation requires separate per-step intelligence/context bindings"
                        .into(),
                );
            }
            if observed_turn_output.is_some() || capture_record_path.is_some() || remember_dev_owner
            {
                return Err(
                    "output generation requires separate per-step observation/capture ownership"
                        .into(),
                );
            }
            Some(OutputGenerationCliOptions {
                profile,
                session_id,
            })
        }
        (Some(_), Some(_)) => {
            return Err(
                "output generation requires an absolute profile path and nonzero session ID".into(),
            );
        }
        _ => {
            return Err(
                "both --output-generation-profile and --output-generation-session-id are required"
                    .into(),
            );
        }
    };
    let journal = journal.ok_or("--journal is required")?;
    let native_capture_config = match (native_capture_config, native_capture_digest) {
        (None, None) => None,
        (Some(path), Some(digest)) if path.is_absolute() && intelligence.is_some() => {
            Some((path, digest))
        }
        (Some(_), Some(_)) => {
            return Err(
                "native capture requires an absolute configuration and intelligence handoff".into(),
            );
        }
        _ => return Err("--native-capture-config and its digest must be supplied together".into()),
    };
    if !journal.is_absolute() {
        return Err("--journal must be absolute".into());
    }
    Ok(Invocation::Run(Box::new(NativeCliOptions {
        agentd_socket: socket.ok_or("--agentd-socket is required")?,
        agent_id: agent_id.ok_or("--agent-id is required")?,
        generation: generation.ok_or("--generation is required")?,
        model: model.ok_or("--model is required")?,
        journal,
        request_id: request_id.ok_or("--request-id is required")?,
        maximum_in_flight: maximum_in_flight.ok_or("--maximum-in-flight is required")?,
        context_query,
        context_delivery,
        final_use_authority_config: final_use_authority_config
            .ok_or("--final-use-authority-config is required")?,
        native_capture_config,
        intelligence,
        observed_turn_output,
        capture_record_path,
        remember_dev_owner,
        output_generation,
        timeout_ms,
    })))
}

#[cfg(test)]
#[path = "native_cli_tests.rs"]
mod tests;

fn validate_context_delivery(
    value: &str,
    query: Option<&str>,
    intelligence: bool,
) -> std::result::Result<NativeContextDelivery, &'static str> {
    match value {
        "attach" => Ok(NativeContextDelivery::Attach),
        "withhold" if query.is_none_or(str::is_empty) => {
            Err("withhold requires a nonempty --context-query")
        }
        "withhold" if intelligence => Err("withhold cannot be combined with --intelligence-*"),
        "withhold" => Ok(NativeContextDelivery::Withhold),
        _ => Err("--context-delivery must be attach or withhold"),
    }
}

#[cfg(test)]
#[path = "bin/hepta-infer-worker/context_delivery_tests.rs"]
mod context_delivery_tests;
