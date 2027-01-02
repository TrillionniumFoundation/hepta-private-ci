//! Parse the native executable's complete invocation before opening owner state
//! or waiting for stdin. Runtime contracts remain validated by their owners.

use std::error::Error as StdError;
use std::path::PathBuf;

type Result<T> = std::result::Result<T, Box<dyn StdError + Send + Sync>>;

#[derive(Debug, Eq, PartialEq)]
pub(super) enum Invocation {
    Help,
    GaussianPairwise(GaussianLocalPurpose),
    Run(Box<NativeCliOptions>),
    Lattice(LatticeCliOptions),
    StoppingComparison(StoppingComparisonCliOptions),
    Authored(AuthoredCliOptions),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum GaussianLocalPurpose {
    FreshTransition,
    DeterministicReplay,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum AuthoredOperation {
    Publish,
    Historical,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct AuthoredCliOptions {
    pub operation: AuthoredOperation,
    pub config: PathBuf,
    pub digest: codex_hepta_types::Digest32,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct StoppingComparisonCliOptions {
    pub config: PathBuf,
    pub digest: codex_hepta_types::Digest32,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct LatticeCliOptions {
    pub config: PathBuf,
    pub digest: codex_hepta_types::Digest32,
    pub state: u8,
}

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
    pub capture_record_path: Option<PathBuf>,
    pub remember_dev_owner: bool,
    pub final_use_authority_config: PathBuf,
    pub intelligence: Option<IntelligenceCliOptions>,
    pub output_generation: Option<OutputGenerationCliOptions>,
    pub timeout_ms: u64,
    pub shared_learning: Option<SharedLearningCliOptions>,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct SharedLearningCliOptions {
    pub path: PathBuf,
    pub digest: codex_hepta_types::Digest32,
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
    let arguments = arguments.into_iter().collect::<Vec<_>>();
    if arguments
        .windows(2)
        .any(|p| p[0] == "--profile" && p[1] == "gaussian-pairwise-frame-v1")
    {
        if arguments.len() != 4
            || arguments[0] != "--profile"
            || arguments[1] != "gaussian-pairwise-frame-v1"
            || arguments[2] != "--local-purpose"
        {
            return Err("Gaussian worker requires only its exact profile and local purpose".into());
        }
        let purpose = match arguments[3].as_str() {
            "fresh-transition" => GaussianLocalPurpose::FreshTransition,
            "deterministic-replay" => GaussianLocalPurpose::DeterministicReplay,
            _ => return Err("invalid Gaussian local purpose".into()),
        };
        return Ok(Invocation::GaussianPairwise(purpose));
    }
    if arguments.windows(2).any(|p| {
        p[0] == "--profile"
            && matches!(
                p[1].as_str(),
                "hcsn-authored-publication" | "hcsn-authored-publication-history"
            )
    }) {
        return parse_authored(arguments);
    }
    if arguments
        .windows(2)
        .any(|p| p[0] == "--profile" && p[1] == "hcsn-stopping-comparison")
    {
        return parse_stopping_comparison(arguments);
    }
    if arguments
        .windows(2)
        .any(|p| p[0] == "--profile" && p[1] == "hcsn-lattice-query")
    {
        return parse_lattice(arguments);
    }
    let mut shared_learning_path = None;
    let mut shared_learning_digest = None;
    let mut socket = None;
    let mut agent_id = None;
    let mut generation = None;
    let mut model = None;
    let mut journal = None;
    let mut request_id = None;
    let mut maximum_in_flight = None;
    let mut context_query = None;
    let mut capture_record_path = None;
    let mut remember_dev_owner = false;
    let mut final_use_authority_config = None;
    let mut intelligence_run_id = None;
    let mut intelligence_revision = None;
    let mut intelligence_context_digest = None;
    let mut intelligence_envelope_digest = None;
    let mut output_generation_profile = None;
    let mut output_generation_session_id = None;
    let mut native_profile_selected = false;
    let mut timeout_ms = 120_000_u64;
    let mut args = arguments.into_iter();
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
            "--capture-native-turn-record" => {
                if capture_record_path.replace(PathBuf::from(value)).is_some() {
                    return Err("capture record destination must be supplied only once".into());
                }
            }
            "--final-use-authority-config" => {
                final_use_authority_config = Some(PathBuf::from(value));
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
            "--shared-learning-config" => {
                if shared_learning_path.is_some() {
                    return Err("duplicate --shared-learning-config".into());
                }
                shared_learning_path = Some(PathBuf::from(value));
            }
            "--shared-learning-config-digest" => {
                if shared_learning_digest.is_some() {
                    return Err("duplicate --shared-learning-config-digest".into());
                }
                shared_learning_digest = Some(value.parse::<codex_hepta_types::Digest32>()?);
            }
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
    let shared_learning = match (shared_learning_path, shared_learning_digest) {
        (None, None) => None,
        (Some(path), Some(digest)) if path.is_absolute() && !digest.is_zero() && intelligence.is_some() =>
            Some(SharedLearningCliOptions { path, digest }),
        _ => return Err("shared learning requires an absolute config, nonzero digest and all intelligence arguments".into()),
    };
    let output_generation = match (output_generation_profile, output_generation_session_id) {
        (None, None) => None,
        (Some(profile), Some(session_id)) if profile.is_absolute() && session_id != 0 => {
            if intelligence.is_some() || context_query.is_some() {
                return Err(
                    "output generation requires separate per-step intelligence/context bindings"
                        .into(),
                );
            }
            if capture_record_path.is_some() || remember_dev_owner {
                return Err(
                    "output generation requires separate per-step native capture ownership".into(),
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
        capture_record_path,
        remember_dev_owner,
        final_use_authority_config: final_use_authority_config
            .ok_or("--final-use-authority-config is required")?,
        intelligence,
        output_generation,
        timeout_ms,
        shared_learning,
    })))
}

fn parse_lattice(arguments: Vec<String>) -> Result<Invocation> {
    let mut seen = std::collections::BTreeSet::new();
    let (mut path, mut digest, mut state) = (None, None, None);
    let mut args = arguments.into_iter();
    while let Some(flag) = args.next() {
        if !seen.insert(flag.clone()) {
            return Err("duplicate lattice query argument".into());
        }
        let value = args.next().ok_or("missing lattice query argument value")?;
        match flag.as_str() {
            "--profile" if value == "hcsn-lattice-query" => {}
            "--query-config" => path = Some(PathBuf::from(value)),
            "--query-config-digest" => digest = Some(value.parse::<codex_hepta_types::Digest32>()?),
            "--state" => state = Some(value.parse::<u8>()?),
            _ => return Err("unknown or mixed lattice query profile argument".into()),
        }
    }
    let options = LatticeCliOptions {
        config: path.ok_or("--query-config required")?,
        digest: digest.ok_or("--query-config-digest required")?,
        state: state.ok_or("--state required")?,
    };
    if !options.config.is_absolute() || options.digest.is_zero() || options.state >= 9 {
        return Err(
            "lattice query requires an absolute pinned config and a declared state 0 through 8"
                .into(),
        );
    }
    Ok(Invocation::Lattice(options))
}

fn parse_stopping_comparison(arguments: Vec<String>) -> Result<Invocation> {
    let mut seen = std::collections::BTreeSet::new();
    let (mut path, mut digest) = (None, None);
    let mut args = arguments.into_iter();
    while let Some(flag) = args.next() {
        if !seen.insert(flag.clone()) {
            return Err("duplicate stopping comparison argument".into());
        }
        let value = args
            .next()
            .ok_or("missing stopping comparison argument value")?;
        match flag.as_str() {
            "--profile" if value == "hcsn-stopping-comparison" => {}
            "--query-config" => path = Some(PathBuf::from(value)),
            "--query-config-digest" => digest = Some(value.parse::<codex_hepta_types::Digest32>()?),
            _ => return Err("unknown or mixed stopping comparison profile argument".into()),
        }
    }
    let options = StoppingComparisonCliOptions {
        config: path.ok_or("--query-config required")?,
        digest: digest.ok_or("--query-config-digest required")?,
    };
    if !options.config.is_absolute() || options.digest.is_zero() {
        return Err("stopping comparison requires an absolute pinned config".into());
    }
    Ok(Invocation::StoppingComparison(options))
}

fn parse_authored(arguments: Vec<String>) -> Result<Invocation> {
    let mut seen = std::collections::BTreeSet::new();
    let (mut operation, mut path, mut digest) = (None, None, None);
    let mut args = arguments.into_iter();
    while let Some(flag) = args.next() {
        if !seen.insert(flag.clone()) {
            return Err("duplicate authored publication argument".into());
        }
        let value = args
            .next()
            .ok_or("missing authored publication argument value")?;
        match flag.as_str() {
            "--profile" if value == "hcsn-authored-publication" => {
                operation = Some(AuthoredOperation::Publish)
            }
            "--profile" if value == "hcsn-authored-publication-history" => {
                operation = Some(AuthoredOperation::Historical)
            }
            "--publication-config" => path = Some(PathBuf::from(value)),
            "--publication-config-digest" => {
                digest = Some(value.parse::<codex_hepta_types::Digest32>()?)
            }
            _ => return Err("unknown or mixed authored publication argument".into()),
        }
    }
    let options = AuthoredCliOptions {
        operation: operation.ok_or("explicit authored publication profile required")?,
        config: path.ok_or("--publication-config required")?,
        digest: digest.ok_or("--publication-config-digest required")?,
    };
    if !options.config.is_absolute() || options.digest.is_zero() {
        return Err("authored publication requires an absolute pinned config".into());
    }
    Ok(Invocation::Authored(options))
}

#[cfg(test)]
#[path = "native_cli_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "native_cli_gaussian_tests.rs"]
mod gaussian_tests;
