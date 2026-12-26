use super::SkillMetadataFile;
use super::resolve_dependencies;
use super::resolve_policy;
use codex_protocol::protocol::Product;
use codex_skills::SkillDependencies;
use codex_skills::SkillPolicy;
use codex_skills::SkillToolDependency;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn metadata_with_callback(field: &str, scalar: &str) -> String {
    format!(
        "dependencies:\n  tools:\n    - type: mcp\n      value: sample\n      description: '  sample tool  '\n      transport: http\n      url: https://example.invalid/mcp\n      oauth:\n        {field}: {scalar}\n"
    )
}

fn expected_dependencies(port: Option<u16>) -> SkillDependencies {
    SkillDependencies {
        tools: vec![SkillToolDependency {
            r#type: "mcp".to_string(),
            value: "sample".to_string(),
            description: Some("sample tool".to_string()),
            transport: Some("http".to_string()),
            command: None,
            url: Some("https://example.invalid/mcp".to_string()),
            oauth_callback_port: port,
        }],
    }
}

#[test]
fn callback_port_integer_styles_reach_the_resolved_dependency() -> TestResult {
    for field in ["callbackPort", "callback_port"] {
        for (scalar, port) in [
            ("7", 7),
            ("+7", 7),
            ("0x7", 7),
            ("0o7", 7),
            ("0b111", 7),
            ("0", 0),
            ("65535", u16::MAX),
        ] {
            let input = metadata_with_callback(field, scalar);
            let parsed: SkillMetadataFile = codex_utils_yaml::from_str_strict(&input)?;
            assert_eq!(
                resolve_dependencies(parsed.dependencies),
                Some(expected_dependencies(Some(port))),
                "{field}: {scalar}"
            );
        }
    }
    Ok(())
}

#[test]
fn callback_port_rejects_quoted_numbers_invalid_ranges_and_duplicates() {
    for field in ["callbackPort", "callback_port"] {
        for scalar in [
            "'7'",
            "\"7\"",
            "!!int '7'",
            "007",
            "1.0",
            "-1",
            "65536",
            "!!str 7",
            "!!int null",
            "[7]",
            "7\n        callbackPort: 8",
        ] {
            let input = metadata_with_callback(field, scalar);
            assert!(
                codex_utils_yaml::from_str_strict::<SkillMetadataFile>(&input).is_err(),
                "{field}: {scalar}"
            );
        }
    }
}

#[test]
fn callback_port_keeps_optional_null_and_checks_aliased_scalar_style() -> TestResult {
    for scalar in ["null", "~", ""] {
        let input = metadata_with_callback("callbackPort", scalar);
        let parsed: SkillMetadataFile = codex_utils_yaml::from_str_strict(&input)?;
        assert_eq!(
            resolve_dependencies(parsed.dependencies),
            Some(expected_dependencies(/*port*/ None))
        );
    }
    let input = metadata_with_callback("callbackPort", "7")
        .replace("oauth:\n        callbackPort: 7", "oauth: {}");
    let parsed: SkillMetadataFile = codex_utils_yaml::from_str_strict(&input)?;
    assert_eq!(
        resolve_dependencies(parsed.dependencies),
        Some(expected_dependencies(/*port*/ None))
    );

    // Unknown metadata fields remain ignorable, but their anchors retain the
    // scalar style when a declared callbackPort consumes the alias.
    let input = format!(
        "seed: &port 7\n{}",
        metadata_with_callback("callbackPort", "*port")
    );
    let parsed: SkillMetadataFile = codex_utils_yaml::from_str_strict(&input)?;
    assert_eq!(
        resolve_dependencies(parsed.dependencies),
        Some(expected_dependencies(Some(7)))
    );
    let quoted = input.replace("seed: &port 7", "seed: &port '7'");
    assert!(codex_utils_yaml::from_str_strict::<SkillMetadataFile>(&quoted).is_err());
    Ok(())
}

#[test]
fn product_policy_uses_current_strict_tags_and_scalar_enum_contract() -> TestResult {
    for product in ["codex", "CODEX", "!!int codex"] {
        let input = format!(
            "policy:\n  allow_implicit_invocation: !!bool 'true'\n  products: [{product}, CHATGPT, ATLAS]\n"
        );
        let parsed: SkillMetadataFile = codex_utils_yaml::from_str_strict(&input)?;
        assert_eq!(
            resolve_policy(parsed.policy),
            Some(SkillPolicy {
                allow_implicit_invocation: Some(true),
                products: vec![Product::Codex, Product::Chatgpt, Product::Atlas],
            })
        );
    }
    for product in ["{codex: null}", "! codex", "!codex true", "!codex null"] {
        let input = format!("policy:\n  products: [{product}]\n");
        assert!(
            codex_utils_yaml::from_str_strict::<SkillMetadataFile>(&input).is_err(),
            "{product}"
        );
    }
    Ok(())
}
