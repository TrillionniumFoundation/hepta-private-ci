//! Serialize the real retained builder, errors and ordered callback observations.
use super::super::PolicyBuilder;
use super::observer::ObservedRule;
use crate::error::Error;
use crate::error::ErrorLocation;
use crate::rule::PrefixRule;
use crate::rule::RuleRef;
use serde_json::json;
use serde_json::Value;
use std::any::Any;
use std::sync::Arc;

fn location(value: &Option<ErrorLocation>) -> Value {
    value.as_ref().map_or(Value::Null, |location| {
        json!({
            "path": location.path,
            "start": [location.range.start.line, location.range.start.column],
            "end": [location.range.end.line, location.range.end.column],
        })
    })
}

pub fn error(value: &Error) -> Value {
    let payload = match value {
        Error::InvalidDecision(text) => json!({"variant":"InvalidDecision","value":text}),
        Error::InvalidPattern(text) => json!({"variant":"InvalidPattern","value":text}),
        Error::InvalidExample(text) => json!({"variant":"InvalidExample","value":text}),
        Error::InvalidRule(text) => json!({"variant":"InvalidRule","value":text}),
        Error::ExampleDidNotMatch {
            rules,
            examples,
            location: at,
        } => json!({
            "variant":"ExampleDidNotMatch","rules":rules,"examples":examples,
            "location":location(at),
        }),
        Error::ExampleDidMatch {
            rule,
            example,
            location: at,
        } => json!({
            "variant":"ExampleDidMatch","rule":rule,"example":example,"location":location(at),
        }),
        Error::Starlark(inner) => json!({
            "variant":"Starlark","display":inner.to_string(),"debug":format!("{inner:?}"),
        }),
    };
    json!({
        "payload":payload, "display":value.to_string(), "debug":format!("{value:?}"),
        "location":location(&value.location()),
    })
}

pub fn result(value: crate::error::Result<()>) -> Value {
    match value {
        Ok(()) => json!({"kind":"ok"}),
        Err(value) => json!({"kind":"error","value":error(&value)}),
    }
}

pub fn panic_payload(value: Box<dyn Any + Send>) -> Value {
    if let Some(text) = value.downcast_ref::<String>() {
        json!({"kind":"panic","payload_type":"String","message":text})
    } else if let Some(text) = value.downcast_ref::<&'static str>() {
        json!({"kind":"panic","payload_type":"str","message":text})
    } else {
        panic!("oracle received an unrepresented panic payload")
    }
}

fn catalogue(builder: &PolicyBuilder) -> Vec<&RuleRef> {
    let mut result: Vec<&RuleRef> = Vec::new();
    for rule in builder
        .pending_example_validations
        .iter()
        .flat_map(|group| &group.rules)
    {
        if !result.iter().any(|existing| Arc::ptr_eq(existing, rule)) {
            result.push(rule);
        }
    }
    let mut entries: Vec<_> = builder.rules_by_program.iter_all().collect();
    entries.sort_by(|a, b| a.0.cmp(b.0));
    for (_, rules) in entries {
        for rule in rules {
            if !result.iter().any(|existing| Arc::ptr_eq(existing, rule)) {
                result.push(rule);
            }
        }
    }
    result
}

fn rule_number(rules: &[&RuleRef], rule: &RuleRef) -> usize {
    rules
        .iter()
        .position(|existing| Arc::ptr_eq(existing, rule))
        .unwrap_or_else(|| panic!("oracle rule catalogue is incomplete"))
}

fn rule_record(rule: &RuleRef) -> Value {
    // Trait upcasting reads the real object without invoking its as_any callback.
    let any: &dyn Any = rule.as_ref();
    let value = if let Some(observed) = any.downcast_ref::<ObservedRule>() {
        json!({"kind":"observed","input":observed.input})
    } else if let Some(prefix) = any.downcast_ref::<PrefixRule>() {
        json!({
            "kind":"prefix","first":prefix.pattern.first.as_ref(),
            "rest":prefix.pattern.rest.iter().map(|token| match token {
                crate::rule::PatternToken::Single(value) => json!({"single":value}),
                crate::rule::PatternToken::Alts(values) => json!({"alts":values}),
            }).collect::<Vec<_>>(),
            "decision":format!("{:?}",prefix.decision),"justification":prefix.justification,
        })
    } else {
        panic!("oracle rule catalogue contains an unrepresented real type")
    };
    json!({"object":value, "strong_count":Arc::strong_count(rule)})
}

pub fn snapshot(builder: &PolicyBuilder) -> Value {
    let rules = catalogue(builder);
    let mut map: Vec<_> = builder.rules_by_program.iter_all().collect();
    map.sort_by(|a, b| a.0.cmp(b.0));
    let mut hosts: Vec<_> = builder.host_executables_by_name.iter().collect();
    hosts.sort_by(|a, b| a.0.cmp(b.0));
    json!({
        "rules":rules.iter().map(|rule| rule_record(rule)).collect::<Vec<_>>(),
        "rules_by_program":map.iter().map(|(program, values)| json!({
            "program":program,
            "rules":values.iter().map(|rule|rule_number(&rules, rule)).collect::<Vec<_>>(),
        })).collect::<Vec<_>>(),
        "pending":builder.pending_example_validations.iter().map(|group|json!({
            "rules":group.rules.iter().map(|rule|rule_number(&rules, rule)).collect::<Vec<_>>(),
            "matches":group.matches,"not_matches":group.not_matches,
            "location":location(&group.location),
        })).collect::<Vec<_>>(),
        "network_rules":builder.network_rules.iter().map(|rule|json!({
            "host":rule.host,"protocol":rule.protocol.as_policy_string(),
            "decision":format!("{:?}",rule.decision),"justification":rule.justification,
        })).collect::<Vec<_>>(),
        "host_executables":hosts.iter().map(|(name, paths)|json!({
            "name":name, "paths":paths.as_ref().iter().map(|path|path.as_path().to_str()
                .unwrap_or_else(||panic!("oracle constructed non-UTF8 path"))).collect::<Vec<_>>(),
            "strong_count":Arc::strong_count(paths),
        })).collect::<Vec<_>>(),
    })
}
