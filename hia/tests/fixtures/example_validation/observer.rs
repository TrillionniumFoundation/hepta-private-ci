//! Real Rule implementations record calls and ownership visible at each call.
use super::types::RuleInput;
use crate::decision::Decision;
use crate::rule::Rule;
use crate::rule::RuleMatch;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde_json::Value;
use serde_json::json;
use std::any::Any;
use std::collections::BTreeMap;
use std::fmt;
use std::sync::Mutex;
use std::sync::Weak;

#[derive(Default)]
pub struct Context {
    pub state: Mutex<Observations>,
}

#[derive(Default)]
pub struct Observations {
    pub rules: Vec<Weak<dyn Rule>>,
    pub hosts: Vec<Weak<[AbsolutePathBuf]>>,
    pub counts: BTreeMap<String, u64>,
    pub trace: Vec<Value>,
}

pub struct ObservedRule {
    pub input: RuleInput,
    pub context: std::sync::Arc<Context>,
}

impl ObservedRule {
    fn observe(&self, operation: &str, command: Option<&[String]>) {
        let should_panic = {
            let mut state = self
                .context
                .state
                .lock()
                .unwrap_or_else(|error| panic!("oracle observation lock poisoned: {error}"));
            let key = format!("{}:{operation}", self.input.id);
            let ordinal = state
                .counts
                .get(&key)
                .copied()
                .unwrap_or_default()
                .checked_add(1)
                .unwrap_or_else(|| panic!("oracle call count overflow"));
            state.counts.insert(key, ordinal);
            let rule_counts: Vec<_> = state.rules.iter().map(Weak::strong_count).collect();
            let host_counts: Vec<_> = state.hosts.iter().map(Weak::strong_count).collect();
            state.trace.push(json!({
                "operation": operation, "rule": self.input.id, "ordinal": ordinal,
                "command": command, "rule_strong_counts": rule_counts,
                "host_strong_counts": host_counts,
            }));
            self.input
                .panic
                .as_ref()
                .filter(|event| event.operation == operation && event.ordinal == ordinal)
                .map(|event| event.message.clone())
        };
        if let Some(message) = should_panic {
            std::panic::panic_any(message);
        }
    }
}

impl fmt::Debug for ObservedRule {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.observe("debug", None);
        formatter.write_str(&self.input.debug_text)
    }
}

impl Rule for ObservedRule {
    fn program(&self) -> &str {
        self.observe("program", None);
        &self.input.program
    }

    fn matches(&self, command: &[String]) -> Option<RuleMatch> {
        self.observe("matches", Some(command));
        if !(self.input.always || self.input.accepted.iter().any(|item| item == command)) {
            return None;
        }
        let payload = if self.input.payload_from_command {
            command.to_vec()
        } else {
            self.input.payload.clone()
        };
        match self.input.match_kind.as_str() {
            "none" => None,
            "prefix" => Some(RuleMatch::PrefixRuleMatch {
                matched_prefix: payload,
                decision: decision(self.input.decision),
                resolved_program: self.input.resolved.as_ref().map(|path| {
                    AbsolutePathBuf::try_from(path.clone())
                        .unwrap_or_else(|error| panic!("oracle absolute path is invalid: {error}"))
                }),
                justification: self.input.justification.clone(),
            }),
            "heuristics" => Some(RuleMatch::HeuristicsRuleMatch {
                command: payload,
                decision: decision(self.input.decision),
            }),
            other => panic!("invalid oracle RuleMatch kind: {other}"),
        }
    }

    fn as_any(&self) -> &dyn Any {
        self.observe("as_any", None);
        self
    }
}

pub fn decision(value: u8) -> Decision {
    match value {
        0 => Decision::Allow,
        1 => Decision::Prompt,
        2 => Decision::Forbidden,
        other => panic!("invalid oracle decision: {other}"),
    }
}

pub fn observations(context: &Context) -> Value {
    let state = context
        .state
        .lock()
        .unwrap_or_else(|error| panic!("oracle observation lock poisoned: {error}"));
    json!({"counts": state.counts, "trace": state.trace,
        "rule_strong_counts":state.rules.iter().map(Weak::strong_count).collect::<Vec<_>>(),
        "host_strong_counts":state.hosts.iter().map(Weak::strong_count).collect::<Vec<_>>()})
}
