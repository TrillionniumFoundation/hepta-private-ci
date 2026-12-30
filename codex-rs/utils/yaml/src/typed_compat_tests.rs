use super::Error;
use super::Kind;
use super::Node;
use super::from_slice;
use super::from_str;
use super::from_str_strict;
use super::options;
use super::scalar_mapping;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use std::collections::BTreeMap;

type TestResult = Result<(), Box<dyn std::error::Error>>;
type TaggedFields = Vec<(String, String, Option<String>)>;

#[test]
fn port_and_manifest_version_retain_integer_style_and_range_rules() -> TestResult {
    for text in ["'7'", "\"7\"", "!!int '7'", "007", "1.0", "-1"] {
        assert!(from_str::<u16>(text).is_err(), "{text}");
        assert!(from_str::<u32>(text).is_err(), "{text}");
        assert!(from_str_strict::<u16>(text).is_err(), "{text}");
        assert!(from_slice::<u32>(text.as_bytes()).is_err(), "{text}");
    }
    for text in ["7", "+7", "0x7", "0o7", "0b111", "!int 7"] {
        assert_eq!(from_str::<u16>(text)?, 7, "{text}");
        assert_eq!(from_str::<u32>(text)?, 7, "{text}");
    }
    assert_eq!(from_str::<u16>("65535")?, u16::MAX);
    assert!(from_str::<u16>("65536").is_err());
    assert_eq!(from_str::<u32>("4294967295")?, u32::MAX);
    assert!(from_str::<u32>("4294967296").is_err());
    Ok(())
}

#[test]
fn unsigned_style_survives_literal_tags_and_alias_replay() -> TestResult {
    assert_eq!(from_str::<u16>("!!int |-\n  7")?, 7);
    for text in ["|-\n  7", "!!int >-\n  7", "!int |-\n  7"] {
        assert!(from_str::<u16>(text).is_err(), "{text}");
    }
    #[derive(Deserialize)]
    struct Ports {
        seed: u16,
        copy: u16,
    }
    let ports: Ports = from_str("seed: &port 7\ncopy: *port")?;
    assert_eq!((ports.seed, ports.copy), (7, 7));
    assert!(from_str::<Ports>("seed: &port '7'\ncopy: *port").is_err());
    Ok(())
}

#[derive(Debug, Deserialize, PartialEq)]
#[serde(rename_all = "lowercase")]
enum Product {
    #[serde(alias = "CODEX")]
    Codex,
    #[serde(alias = "CHATGPT")]
    Chatgpt,
}

#[test]
fn product_enum_preserves_scalar_and_tagged_unit_rules() -> TestResult {
    for text in ["codex", "CODEX", "!!int codex", "!codex null", "!CODEX ~"] {
        assert_eq!(from_str::<Product>(text)?, Product::Codex);
    }
    for text in [
        "{codex: null}",
        "! codex",
        "!codex true",
        "!codex ''",
        "!codex []",
        "!codex {}",
        "!codex 'null'",
    ] {
        assert!(from_str::<Product>(text).is_err(), "{text}");
    }
    Ok(())
}

#[test]
fn strict_enum_entry_keeps_unsupported_tag_rejection() -> TestResult {
    assert_eq!(from_str_strict::<Product>("CODEX")?, Product::Codex);
    for text in ["!codex null", "!CODEX ~", "!codex true", "{codex: null}"] {
        assert!(from_str_strict::<Product>(text).is_err(), "{text}");
    }
    assert!(from_str_strict::<Option<String>>("!secret null").is_err());
    Ok(())
}

fn tagged_fields(input: &str) -> Result<TaggedFields, Box<dyn std::error::Error>> {
    let value: Node = from_str(input)?;
    let Kind::Mapping(entries) = value.kind else {
        return Err("expected a mapping".into());
    };
    entries
        .into_iter()
        .map(|(key, value)| {
            let Kind::String(key) = key.kind else {
                return Err("expected a string key".into());
            };
            let Kind::String(text) = value.kind else {
                return Err("expected tagged scalar text".into());
            };
            Ok((key, text, value.application_tag))
        })
        .collect()
}

#[test]
fn aliases_preserve_local_tags_and_values() -> TestResult {
    let input = "seed: &a !int '001'\ncopy: *a";
    assert_eq!(
        tagged_fields(input)?,
        vec![
            (
                "seed".to_string(),
                "001".to_string(),
                Some("!int".to_string())
            ),
            (
                "copy".to_string(),
                "001".to_string(),
                Some("!int".to_string())
            ),
        ]
    );
    assert_eq!(
        scalar_mapping(&format!("{input}\nname: demo"))?,
        Some(vec![
            ("seed".to_string(), None),
            ("copy".to_string(), None),
            ("name".to_string(), Some("demo".to_string())),
        ])
    );
    Ok(())
}

#[test]
fn application_value_tags_do_not_force_core_numeric_or_null_resolution() -> TestResult {
    for (tag, scalar, expected) in [
        ("!float", "1e999", "1e999"),
        ("!null", "'null'", "null"),
        ("!bool", "'false'", "false"),
    ] {
        let input = format!("seed: &a {tag} {scalar}\ncopy: *a");
        assert_eq!(
            tagged_fields(&input)?,
            vec![
                (
                    "seed".to_string(),
                    expected.to_string(),
                    Some(tag.to_string())
                ),
                (
                    "copy".to_string(),
                    expected.to_string(),
                    Some(tag.to_string())
                ),
            ]
        );
    }
    assert!(scalar_mapping("value: !!float 1e999").is_err());
    assert!(scalar_mapping("value: !!int '001'").is_err());
    Ok(())
}

#[test]
fn current_explicit_string_and_null_contracts_remain_strict() -> TestResult {
    assert_eq!(from_str::<String>("007")?, "007");
    assert_eq!(from_str::<String>("'null'")?, "null");
    assert_eq!(from_str::<String>("--- !!str")?, "");
    assert_eq!(from_str::<Option<String>>("null")?, None);
    assert_eq!(from_str::<Option<String>>("!!null 'null'")?, None);
    for text in ["", "---", "~", "!!int hello", "!!int 7"] {
        assert!(from_str::<String>(text).is_err(), "{text}");
    }
    for text in ["!!int null", "!!int ~", "!!int"] {
        assert!(from_str::<Option<u16>>(text).is_err(), "{text}");
    }
    assert!(from_str::<bool>("!!bool 'true'")?);
    assert!(from_str::<Vec<String>>("---")?.is_empty());
    assert!(from_str::<BTreeMap<String, String>>("---")?.is_empty());
    let tagged: Node = from_str("--- !local")?;
    assert!(matches!(tagged.kind, Kind::Null));
    assert_eq!(tagged.application_tag.as_deref(), Some("!local"));
    Ok(())
}

#[test]
fn typed_maps_keep_current_duplicate_rejection_and_resolved_tag_identity() -> TestResult {
    assert!(from_str::<BTreeMap<String, String>>("key: first\nkey: second").is_err());
    for text in [
        ".nan: first\n.NaN: second",
        "0.0: first\n-0.0: second",
        "? {a: 1, b: 2}\n: first\n? {b: 2, a: 1}\n: second",
        "!custom 1: first\n!custom 1: second",
    ] {
        assert!(scalar_mapping(text).is_err(), "{text}");
    }
    assert_eq!(scalar_mapping("1: integer\n1.0: float")?, Some(vec![]));
    let distinct: Node = from_str("1: integer\n1.0: float")?;
    let Kind::Mapping(entries) = distinct.kind else {
        return Err("expected a mapping".into());
    };
    assert_eq!(entries.len(), 2);
    // Distinct resolved application tags keep the current private key identity.
    assert_eq!(
        scalar_mapping("!custom 1: first\n!<!!custom> 1: second")?,
        Some(vec![])
    );
    Ok(())
}

#[test]
fn depth_budget_returns_errors_before_stack_exhaustion() -> TestResult {
    std::thread::Builder::new()
        .stack_size(2 * 1024 * 1024)
        .spawn(|| -> Result<(), String> {
            for (open, close) in [
                ("[", "]"),
                ("!local [", "]"),
                ("{x: ", "}"),
                ("!local {x: ", "}"),
            ] {
                let allowed = format!("{}x{}", open.repeat(64), close.repeat(64));
                let denied = format!("{}x{}", open.repeat(65), close.repeat(65));
                from_str::<Node>(&allowed).map_err(|error| error.to_string())?;
                let error = from_str::<Node>(&denied)
                    .err()
                    .ok_or("depth limit accepted")?;
                assert!(error.to_string().contains("depth"), "{error}");
            }
            Ok(())
        })?
        .join()
        .map_err(|_| "YAML depth validation thread panicked")??;
    Ok(())
}

#[test]
fn compatibility_dispatch_keeps_event_scalar_and_alias_budgets() -> TestResult {
    let mut limited = options();
    limited
        .budget
        .as_mut()
        .ok_or("missing default budget")?
        .max_events = 2;
    let event_error = serde_saphyr::from_str_with_options::<Node>("[a,b,c]", limited)
        .err()
        .ok_or("event budget accepted")?;
    assert!(matches!(
        event_error.without_snippet(),
        Error::Budget { .. }
    ));
    let mut limited = options();
    limited
        .budget
        .as_mut()
        .ok_or("missing default budget")?
        .max_total_scalar_bytes = 0;
    let scalar_error = serde_saphyr::from_str_with_options::<String>("text", limited)
        .err()
        .ok_or("scalar budget accepted")?;
    assert!(matches!(
        scalar_error.without_snippet(),
        Error::Budget { .. }
    ));
    let mut limited = options();
    limited
        .budget
        .as_mut()
        .ok_or("missing default budget")?
        .max_total_scalar_bytes = 0;
    assert!(serde_saphyr::from_str_with_options::<String>("---", limited).is_err());
    for input in [
        "a: &a !local x\nb: *a\nc: *a\nd: *a",
        "a: &a !int '001'\nb: *a\nc: *a\nd: *a",
    ] {
        let mut limited = options();
        limited.alias_limits.max_total_replayed_events = 2;
        assert!(serde_saphyr::from_str_with_options::<Node>(input, limited).is_err());
    }
    assert!(from_str::<Node>("a: &a [*a]").is_err());
    assert!(from_str::<Node>("a: *missing").is_err());
    Ok(())
}

#[test]
fn malformed_encoding_and_multiple_documents_remain_errors() {
    assert!(from_slice::<Node>(&[0xff, 0xff, 0xff]).is_err());
    assert!(from_str::<Node>("a: 1\n---\nb: 2").is_err());
    assert!(from_str::<Node>("[").is_err());
}
