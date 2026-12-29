//! Thin child of the real parser module: constructs full real objects and calls
//! the unchanged owner. No replacement policy, validator or expected result.
#[path = "observer.rs"]
mod observer;
#[path = "records.rs"]
mod records;
#[path = "types.rs"]
mod types;

use super::PolicyBuilder;
use super::PolicyParser;
use crate::error::ErrorLocation;
use crate::error::TextPosition;
use crate::error::TextRange;
use crate::policy::MatchOptions;
use crate::rule::NetworkRule;
use crate::rule::NetworkRuleProtocol;
use crate::rule::PatternToken;
use crate::rule::PrefixPattern;
use crate::rule::PrefixRule;
use crate::rule::RuleRef;
use codex_utils_absolute_path::AbsolutePathBuf;
use observer::Context;
use observer::ObservedRule;
use observer::decision;
use serde_json::Value;
use serde_json::json;
use std::collections::BTreeSet;
use std::fs::File;
use std::io::BufRead;
use std::io::BufReader;
use std::io::BufWriter;
use std::io::Write;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;
use std::sync::Arc;
use types::Case;

fn make_rule(input: &types::RuleInput, context: &Arc<Context>) -> RuleRef {
    match input.kind.as_str() {
        "observed" => Arc::new(ObservedRule {
            input: input.clone(),
            context: Arc::clone(context),
        }),
        "prefix" => Arc::new(PrefixRule {
            pattern: PrefixPattern {
                first: Arc::from(input.program.as_str()),
                rest: input
                    .pattern
                    .iter()
                    .map(|token| {
                        if token.single {
                            assert_eq!(
                                token.alternatives.len(),
                                1,
                                "invalid oracle Single description"
                            );
                            PatternToken::Single(token.alternatives[0].clone())
                        } else {
                            PatternToken::Alts(token.alternatives.clone())
                        }
                    })
                    .collect::<Vec<_>>()
                    .into(),
            },
            decision: decision(input.decision),
            justification: input.justification.clone(),
        }),
        other => panic!("invalid oracle rule kind: {other}"),
    }
}

fn build_direct(
    rules: &[types::RuleInput],
    groups: &[types::GroupInput],
    map: &[types::MapEntry],
    networks: &[types::NetworkInput],
    hosts: &[types::HostInput],
) -> (PolicyBuilder, Arc<Context>) {
    let context = Arc::new(Context::default());
    assert_eq!(
        rules
            .iter()
            .map(|rule| &rule.id)
            .collect::<BTreeSet<_>>()
            .len(),
        rules.len(),
        "oracle rule IDs must be unique"
    );
    let bank: Vec<RuleRef> = rules.iter().map(|rule| make_rule(rule, &context)).collect();
    let mut builder = PolicyBuilder::new();
    for entry in map {
        for &index in &entry.rules {
            builder
                .rules_by_program
                .insert(entry.program.clone(), bank[index].clone());
        }
    }
    for group in groups {
        builder.add_pending_example_validation(
            group
                .rules
                .iter()
                .map(|&index| bank[index].clone())
                .collect(),
            group.matches.clone(),
            group.not_matches.clone(),
            group.location.as_ref().map(|location| ErrorLocation {
                path: location.path.clone(),
                range: TextRange {
                    start: TextPosition {
                        line: location.start_line,
                        column: location.start_column,
                    },
                    end: TextPosition {
                        line: location.end_line,
                        column: location.end_column,
                    },
                },
            }),
        );
    }
    for network in networks {
        builder.network_rules.push(NetworkRule {
            host: network.host.clone(),
            protocol: match network.protocol {
                0 => NetworkRuleProtocol::Http,
                1 => NetworkRuleProtocol::Https,
                2 => NetworkRuleProtocol::Socks5Tcp,
                3 => NetworkRuleProtocol::Socks5Udp,
                other => panic!("invalid oracle network protocol: {other}"),
            },
            decision: decision(network.decision),
            justification: network.justification.clone(),
        });
    }
    for host in hosts {
        builder.add_host_executable(
            host.name.clone(),
            host.paths
                .iter()
                .map(|path| {
                    AbsolutePathBuf::try_from(path.clone())
                        .unwrap_or_else(|error| panic!("invalid oracle host path: {error}"))
                })
                .collect(),
        );
    }
    {
        let mut observations = context
            .state
            .lock()
            .unwrap_or_else(|error| panic!("oracle observation lock poisoned: {error}"));
        observations.rules = bank.iter().map(Arc::downgrade).collect();
        let mut ordered_hosts: Vec<_> = builder.host_executables_by_name.iter().collect();
        ordered_hosts.sort_by(|a, b| a.0.cmp(b.0));
        observations.hosts = ordered_hosts
            .iter()
            .map(|(_, paths)| Arc::downgrade(paths))
            .collect();
    }
    drop(bank);
    (builder, context)
}

fn execute(case: &Case) -> Value {
    match case {
        Case::Direct {
            label,
            rules,
            groups,
            builder_map,
            networks,
            hosts,
            starts,
        } => {
            let (builder, context) = build_direct(rules, groups, builder_map, networks, hosts);
            let mut calls = Vec::new();
            for &start in starts {
                let before = records::snapshot(&builder);
                let start = usize::try_from(start).unwrap_or_else(|_| {
                    panic!("oracle start cannot be represented on this target")
                });
                let result = catch_unwind(AssertUnwindSafe(|| {
                    builder.validate_pending_examples_from(start)
                }));
                let outcome = match result {
                    Ok(result) => records::result(result),
                    Err(payload) => records::panic_payload(payload),
                };
                calls.push(json!({
                    "start":start, "before":before, "outcome":outcome,
                    "after":records::snapshot(&builder),
                    "observations":observer::observations(&context),
                }));
            }
            let retained = records::snapshot(&builder);
            drop(builder);
            json!({
                "label":label,"kind":"direct","calls":calls,"retained":retained,
                "observations_after_drop":observer::observations(&context),
            })
        }
        Case::Parse {
            label,
            files,
            queries,
        } => {
            let mut parser = PolicyParser::new();
            let mut calls = Vec::new();
            for source in files {
                let before = records::snapshot(&parser.builder.borrow());
                let result = catch_unwind(AssertUnwindSafe(|| {
                    parser.parse(&source.identifier, &source.body)
                }));
                let outcome = match result {
                    Ok(result) => records::result(result),
                    Err(payload) => records::panic_payload(payload),
                };
                calls.push(json!({
                    "identifier":source.identifier, "before":before, "outcome":outcome,
                    "after":records::snapshot(&parser.builder.borrow()),
                }));
            }
            let retained = records::snapshot(&parser.builder.borrow());
            let policy = parser.build();
            let query_results: Vec<_> = queries
                .iter()
                .map(|command| {
                    let result = policy.matches_for_command_with_options(
                        command,
                        None,
                        &MatchOptions {
                            resolve_host_executables: true,
                        },
                    );
                    json!({"command":command,"matches":result})
                })
                .collect();
            json!({
                "label":label,"kind":"parse","calls":calls,"retained":retained,
                "query_results":query_results,
            })
        }
    }
}

pub(crate) fn run() {
    let arguments: Vec<_> = std::env::args_os().collect();
    assert_eq!(
        arguments.len(),
        3,
        "oracle requires input and fresh output paths"
    );
    let input = File::open(&arguments[1]).unwrap_or_else(|error| panic!("input open: {error}"));
    let output =
        File::create_new(&arguments[2]).unwrap_or_else(|error| panic!("output create: {error}"));
    let mut output = BufWriter::new(output);
    let mut labels = BTreeSet::new();
    let mut count = 0_u64;
    let mut direct = 0_u64;
    let mut parsed = 0_u64;
    let previous_hook = std::panic::take_hook();
    std::panic::set_hook(Box::new(|_| {}));
    for line in BufReader::new(input).lines() {
        let line = line.unwrap_or_else(|error| panic!("input read: {error}"));
        let case: Case =
            serde_json::from_str(&line).unwrap_or_else(|error| panic!("input decode: {error}"));
        assert!(
            labels.insert(case.label().to_string()),
            "duplicate oracle case label"
        );
        match &case {
            Case::Direct { .. } => direct += 1,
            Case::Parse { .. } => parsed += 1,
        }
        let result = execute(&case);
        serde_json::to_writer(&mut output, &result)
            .unwrap_or_else(|error| panic!("output encode: {error}"));
        output
            .write_all(b"\n")
            .unwrap_or_else(|error| panic!("output newline: {error}"));
        count += 1;
    }
    std::panic::set_hook(previous_hook);
    output
        .flush()
        .unwrap_or_else(|error| panic!("output flush: {error}"));
    println!(
        "example_validation_whole_object={}",
        json!({
            "passed":true,"cases":count,"direct":direct,"parse":parsed,
            "complete_real_object_outputs_written":true,
        })
    );
}
