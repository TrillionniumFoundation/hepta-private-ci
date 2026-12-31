use super::PendingExampleValidation;
use super::PolicyBuilder;
use super::PolicyParser;
use crate::Decision;
use crate::Error;
use crate::ErrorLocation;
use crate::MatchOptions;
use crate::Rule;
use crate::RuleMatch;
use crate::RuleRef;
use crate::TextPosition;
use crate::TextRange;
use pretty_assertions::assert_eq;
use std::any::Any;
use std::fmt;
use std::panic::AssertUnwindSafe;
use std::sync::Arc;
use std::sync::Mutex;

type Trace = Arc<Mutex<Vec<String>>>;
struct TracedRule {
    label: &'static str,
    program: &'static str,
    accepted: &'static str,
    panic_at: Option<&'static str>,
    trace: Trace,
}
impl TracedRule {
    fn record(&self, operation: &'static str) {
        self.trace
            .lock()
            .unwrap_or_else(|error| panic!("trace lock failed: {error}"))
            .push(format!("{operation}:{}", self.label));
        if self.panic_at == Some(operation) {
            panic!("intentional rule callback failure");
        }
    }
}
impl fmt::Debug for TracedRule {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.record("debug");
        write!(formatter, "TracedRule({})", self.label)
    }
}
impl Rule for TracedRule {
    fn program(&self) -> &str {
        self.record("program");
        self.program
    }
    fn matches(&self, command: &[String]) -> Option<RuleMatch> {
        self.record("match");
        command
            .get(1)
            .is_some_and(|argument| argument == self.accepted)
            .then(|| RuleMatch::HeuristicsRuleMatch {
                command: vec![self.label.to_string()],
                decision: Decision::Allow,
            })
    }
    fn as_any(&self) -> &dyn Any {
        self
    }
}
fn rule(
    trace: &Trace,
    label: &'static str,
    program: &'static str,
    accepted: &'static str,
    panic_at: Option<&'static str>,
) -> RuleRef {
    Arc::new(TracedRule {
        label,
        program,
        accepted,
        panic_at,
        trace: Arc::clone(trace),
    })
}
fn command(program: &str, argument: &str) -> Vec<String> {
    vec![program.to_string(), argument.to_string()]
}
fn group(
    rules: Vec<RuleRef>,
    matches: Vec<Vec<String>>,
    not_matches: Vec<Vec<String>>,
) -> PendingExampleValidation {
    PendingExampleValidation {
        rules,
        matches,
        not_matches,
        location: None,
    }
}
fn builder(groups: Vec<PendingExampleValidation>) -> PolicyBuilder {
    let mut builder = PolicyBuilder::new();
    builder.pending_example_validations = groups;
    builder
}
fn trace_values(trace: &Trace) -> Vec<String> {
    trace
        .lock()
        .unwrap_or_else(|error| panic!("trace lock failed: {error}"))
        .clone()
}

#[test]
fn negative_first_preserves_complete_current_command_callbacks() {
    let trace = Trace::default();
    let builder = builder(vec![group(
        vec![
            rule(&trace, "first", "p", "yes", None),
            rule(&trace, "second", "p", "yes", None),
        ],
        vec![command("p", "no")],
        vec![command("p", "yes"), command("p", "later")],
    )]);
    let error = match builder.validate_pending_examples_from(0) {
        Err(error) => error,
        Ok(()) => panic!("a matching negative must fail"),
    };
    let Error::ExampleDidMatch {
        rule,
        example,
        location,
    } = error
    else {
        panic!("negative validation must be the first error");
    };
    assert_eq!(
        rule,
        "HeuristicsRuleMatch { command: [\"first\"], decision: Allow }"
    );
    assert_eq!(example, "p yes");
    assert_eq!(location, None);
    assert_eq!(
        trace_values(&trace)
            .into_iter()
            .filter(|entry| entry.starts_with("match:"))
            .collect::<Vec<_>>(),
        vec!["match:first", "match:second"]
    );
}

#[test]
fn positive_misses_keep_duplicates_render_fallback_and_debug_order() {
    let trace = Trace::default();
    let builder = builder(vec![group(
        vec![
            rule(&trace, "first", "p", "yes", None),
            rule(&trace, "second", "p", "yes", None),
        ],
        vec![command("p", "no"), command("p", "\0"), command("p", "no")],
        Vec::new(),
    )]);
    let error = match builder.validate_pending_examples_from(0) {
        Err(error) => error,
        Ok(()) => panic!("unmatched positives must fail"),
    };
    let Error::ExampleDidNotMatch {
        rules,
        examples,
        location,
    } = error
    else {
        panic!("all positive misses must be collected");
    };
    assert_eq!(rules, vec!["TracedRule(first)", "TracedRule(second)"]);
    assert_eq!(examples, vec!["p no", "unable to render example", "p no"]);
    assert_eq!(location, None);
    assert_eq!(
        trace_values(&trace)
            .into_iter()
            .filter(|entry| !entry.starts_with("program:"))
            .collect::<Vec<_>>(),
        vec![
            "match:first",
            "match:second",
            "match:first",
            "match:second",
            "match:first",
            "match:second",
            "match:first",
            "match:second",
            "match:first",
            "match:second",
            "match:first",
            "match:second",
            "debug:first",
            "debug:second"
        ]
    );
}

#[test]
fn pending_groups_are_isolated_and_first_failure_stops_later_setup() {
    let trace = Trace::default();
    let mut failing = group(
        vec![rule(&trace, "second", "q", "yes", None)],
        vec![command("p", "yes")],
        Vec::new(),
    );
    let location = ErrorLocation {
        path: "policy.rules".to_string(),
        range: TextRange {
            start: TextPosition { line: 7, column: 2 },
            end: TextPosition { line: 8, column: 3 },
        },
    };
    failing.location = Some(location.clone());
    let builder = builder(vec![
        group(
            vec![rule(&trace, "first", "p", "yes", None)],
            vec![command("p", "yes")],
            Vec::new(),
        ),
        failing,
        group(
            vec![rule(&trace, "later", "p", "yes", Some("program"))],
            Vec::new(),
            Vec::new(),
        ),
    ]);
    let error = match builder.validate_pending_examples_from(0) {
        Err(error) => error,
        Ok(()) => panic!("a prior group's rule must not validate the next group"),
    };
    let Error::ExampleDidNotMatch {
        rules,
        examples,
        location: actual_location,
    } = error
    else {
        panic!("the second group must report its own positive failure");
    };
    assert_eq!(rules, vec!["TracedRule(second)"]);
    assert_eq!(examples, vec!["p yes"]);
    assert_eq!(actual_location, Some(location));
    assert!(
        !trace_values(&trace)
            .iter()
            .any(|entry| entry.contains("later"))
    );
}

#[test]
fn empty_example_groups_still_build_rules_and_start_skips_prior_groups() {
    let trace = Trace::default();
    let builder = builder(vec![
        group(
            vec![rule(&trace, "skip", "p", "yes", Some("program"))],
            Vec::new(),
            Vec::new(),
        ),
        group(
            vec![rule(&trace, "empty", "p", "yes", None)],
            Vec::new(),
            Vec::new(),
        ),
    ]);
    assert!(builder.validate_pending_examples_from(1).is_ok());
    assert_eq!(trace_values(&trace), vec!["program:empty"]);
    assert!(builder.validate_pending_examples_from(2).is_ok());
    assert_eq!(trace_values(&trace), vec!["program:empty"]);
    assert!(
        std::panic::catch_unwind(AssertUnwindSafe(
            || builder.validate_pending_examples_from(3)
        ))
        .is_err()
    );
    assert_eq!(trace_values(&trace), vec!["program:empty"]);
}

#[test]
fn callback_panics_stop_at_the_original_effect() {
    for operation in ["program", "match", "debug"] {
        let trace = Trace::default();
        let builder = builder(vec![group(
            vec![
                rule(&trace, "first", "p", "yes", Some(operation)),
                rule(&trace, "later", "p", "yes", None),
            ],
            vec![command("p", "no"), command("p", "again")],
            Vec::new(),
        )]);
        assert!(
            std::panic::catch_unwind(AssertUnwindSafe(
                || builder.validate_pending_examples_from(0)
            ))
            .is_err()
        );
        let expected = match operation {
            "program" => vec!["program:first"],
            "match" => vec!["program:first", "program:later", "match:first"],
            "debug" => vec![
                "program:first",
                "program:later",
                "match:first",
                "match:later",
                "match:first",
                "match:later",
                "match:first",
                "match:later",
                "match:first",
                "match:later",
                "debug:first",
            ],
            _ => unreachable!("the test uses only actual Rule effects"),
        };
        assert_eq!(trace_values(&trace), expected);
    }
}

#[test]
fn parse_failure_keeps_existing_state_and_later_parse_validates_only_new_groups() {
    let mut parser = PolicyParser::new();
    assert!(
        parser
            .parse(
                "first.rules",
                "prefix_rule(pattern = [\"first\"], match = [\"missing\"])"
            )
            .is_err()
    );
    assert!(
        parser
            .parse(
                "second.rules",
                "prefix_rule(pattern = [\"second\"], match = [\"second\"])"
            )
            .is_ok()
    );
    let policy = parser.build();
    let options = MatchOptions {
        resolve_host_executables: true,
    };
    assert_eq!(
        policy
            .matches_for_command_with_options(&["first".to_string()], None, &options)
            .len(),
        1
    );
    assert_eq!(
        policy
            .matches_for_command_with_options(&["second".to_string()], None, &options)
            .len(),
        1
    );
}

#[test]
fn late_host_executable_binding_is_visible_to_pending_validation() {
    let mut parser = PolicyParser::new();
    let program = std::env::temp_dir().join("hia-example-host").join("git");
    let program = program.to_string_lossy();
    let source = format!(
        "prefix_rule(pattern = [\"git\"], match = [[{program:?}, \"status\"]])\nhost_executable(name = \"git\", paths = [{program:?}])\n"
    );
    assert!(parser.parse("host.rules", &source).is_ok());
}

#[test]
fn complete_positive_collection_exceeds_one_mebibyte_without_a_list_cap() {
    let trace = Trace::default();
    let argument = "x".repeat(4097);
    let examples = vec![command("p", &argument); 257];
    assert!(examples.iter().flatten().map(String::len).sum::<usize>() > 1024 * 1024);
    let builder = builder(vec![group(
        vec![rule(&trace, "one", "p", "yes", None)],
        examples,
        Vec::new(),
    )]);
    let error = match builder.validate_pending_examples_from(0) {
        Err(error) => error,
        Ok(()) => panic!("every large example is unmatched"),
    };
    let Error::ExampleDidNotMatch {
        rules,
        examples,
        location,
    } = error
    else {
        panic!("the complete positive error must be retained");
    };
    assert_eq!(rules, vec!["TracedRule(one)"]);
    assert_eq!(examples, vec![format!("p {argument}"); 257]);
    assert_eq!(location, None);
    assert_eq!(
        trace_values(&trace)
            .iter()
            .filter(|entry| entry.as_str() == "match:one")
            .count(),
        2 * 257
    );
}
