//! Complete pending-example validation, scheduled by the HIA continuation.
//!
//! This private child of parser keeps the original Rust effect owners. It
//! performs one admitted effect at a time and never chooses a policy fallback.

#[path = "hia_native_example_validation_wire.rs"]
mod wire;

use super::PolicyBuilder;
use super::attach_validation_location;
use crate::error::Error;
use crate::error::Result;
use crate::policy::MatchOptions;
use crate::policy::Policy;
use multimap::MultiMap;
use shlex::try_join;
use wire::Action;
use wire::Event;
use wire::Session;
use wire::count;

pub(super) fn validate_pending_examples_from(builder: &PolicyBuilder, start: usize) -> Result<()> {
    // Preserve the original slice-indexing behavior before invoking HIA.
    let pending = &builder.pending_example_validations[start..];
    let mut session = Session::begin(pending.len());
    let mut rules_by_program = None;
    let mut policy = None;
    let mut unmatched_examples = Vec::new();
    let mut diagnostic_rules = Vec::new();
    let options = MatchOptions {
        resolve_host_executables: true,
    };

    loop {
        let command = session.command();
        if matches!(command.action, Action::Done) {
            return Ok(());
        }
        let validation = pending
            .get(command.group)
            .unwrap_or_else(|| panic!("HIA example validation group is out of bounds"));
        match command.action {
            Action::Done => unreachable!("completion was handled above"),
            Action::InspectGroup => {
                assert!(
                    policy.is_none(),
                    "HIA example validation retained the previous Policy"
                );
                assert!(
                    rules_by_program.is_none(),
                    "HIA example validation repeated group setup"
                );
                rules_by_program = Some(MultiMap::new());
                session.acknowledge(
                    Event::GroupMetadata,
                    [
                        count(validation.rules.len()),
                        count(validation.not_matches.len()),
                        count(validation.matches.len()),
                        0,
                    ],
                );
            }
            Action::InsertRule => {
                let rule = &validation.rules[command.index];
                rules_by_program
                    .as_mut()
                    .unwrap_or_else(|| panic!("HIA example validation has no rule map"))
                    .insert(rule.program().to_string(), rule.clone());
                session.acknowledge(Event::RuleInserted, [count(command.index), 0, 0, 0]);
            }
            Action::CreatePolicy => {
                let rules = rules_by_program
                    .take()
                    .unwrap_or_else(|| panic!("HIA example validation has no completed rule map"));
                policy = Some(Policy::from_parts(
                    rules,
                    Vec::new(),
                    builder.host_executables_by_name.clone(),
                ));
                session.acknowledge(Event::PolicyCreated, [0; 4]);
            }
            Action::MatchNegative => {
                let example = &validation.not_matches[command.index];
                let matches = current_policy(&policy).matches_for_command_with_options(
                    example, /*heuristics_fallback*/ None, &options,
                );
                session.acknowledge(
                    Event::NegativeObserved,
                    [count(command.index), u64::from(!matches.is_empty()), 0, 0],
                );
                let failure = if matches!(session.command().action, Action::RejectNegative) {
                    let rule = matches.first().unwrap_or_else(|| {
                        panic!("HIA example validation rejected a negative without a match")
                    });
                    Some(Error::ExampleDidMatch {
                        rule: format!("{rule:?}"),
                        example: try_join(example.iter().map(String::as_str))
                            .unwrap_or_else(|_| "unable to render example".to_string()),
                        location: None,
                    })
                } else {
                    None
                };
                // The original match temporary lives through error creation,
                // but is dropped before map_err clones the group location.
                drop(matches);
                if let Some(error) = failure {
                    return Err(attach_validation_location(
                        error,
                        validation.location.clone(),
                    ));
                }
            }
            Action::MatchPositive => {
                let example = &validation.matches[command.index];
                let matched = !current_policy(&policy)
                    .matches_for_command_with_options(
                        example, /*heuristics_fallback*/ None, &options,
                    )
                    .is_empty();
                // The original match temporary is already dropped here.
                session.acknowledge(
                    Event::PositiveObserved,
                    [count(command.index), u64::from(matched), 0, 0],
                );
            }
            Action::RenderMiss => {
                let example = &validation.matches[command.index];
                unmatched_examples.push(
                    try_join(example.iter().map(String::as_str))
                        .unwrap_or_else(|_| "unable to render example".to_string()),
                );
                session.acknowledge(
                    Event::MissRendered,
                    [count(command.index), count(unmatched_examples.len()), 0, 0],
                );
            }
            Action::PrepareRuleDebug => {
                // The original exact-size rule iterator allocates its result
                // only after every positive example has been visited.
                diagnostic_rules = Vec::with_capacity(validation.rules.len());
                session.acknowledge(Event::RuleDebugPrepared, [0; 4]);
            }
            Action::DebugRule => {
                let rule = &validation.rules[command.index];
                diagnostic_rules.push(format!("{rule:?}"));
                session.acknowledge(Event::RuleDebugged, [count(command.index), 0, 0, 0]);
            }
            Action::RejectPositive => {
                let error = Error::ExampleDidNotMatch {
                    rules: diagnostic_rules,
                    examples: unmatched_examples,
                    location: None,
                };
                return Err(attach_validation_location(
                    error,
                    validation.location.clone(),
                ));
            }
            Action::ReleaseGroup => {
                assert!(
                    unmatched_examples.is_empty(),
                    "HIA example validation lost positive failures"
                );
                assert!(
                    diagnostic_rules.is_empty(),
                    "HIA example validation lost rule diagnostics"
                );
                drop(policy.take());
                session.acknowledge(Event::GroupReleased, [count(command.group), 0, 0, 0]);
            }
            Action::RejectNegative => {
                unreachable!("negative error must retain its original match result");
            }
        }
    }
}

fn current_policy(policy: &Option<Policy>) -> &Policy {
    policy
        .as_ref()
        .unwrap_or_else(|| panic!("HIA example validation has no current Policy"))
}
