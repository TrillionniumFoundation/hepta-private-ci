use super::*;
use pretty_assertions::assert_eq;

const PROFILE: RewriteProfile = RewriteProfile::new("CLAUDE.md", &[]);

#[test]
fn yaml_frontmatter_preserves_scalars_and_denies_ambiguous_metadata() {
    let (metadata, error) = parse_frontmatter(
        "name: verified\ndescription: A bounded helper\nenabled: true\nsteps: [a, b]\n",
    );
    assert!(
        error.is_none(),
        "valid YAML frontmatter must remain parseable"
    );
    assert_eq!(
        metadata.get("name").and_then(FrontmatterValue::as_scalar),
        Some("verified")
    );
    assert_eq!(
        metadata
            .get("description")
            .and_then(FrontmatterValue::as_scalar),
        Some("A bounded helper")
    );
    assert_eq!(
        metadata
            .get("enabled")
            .and_then(FrontmatterValue::as_scalar),
        Some("true")
    );
    assert!(
        metadata
            .get("steps")
            .is_some_and(|entry| entry.as_scalar().is_none())
    );

    let (_, duplicate) = parse_frontmatter("name: original\nname: forged\n");
    assert!(duplicate.is_some(), "duplicated identity must fail closed");
    let (_, malformed) = parse_frontmatter("name: [unterminated\n");
    assert!(malformed.is_some(), "malformed YAML must fail closed");
}

#[test]
fn safe_yaml_string_keys_keep_trim_and_scalar_semantics() -> io::Result<()> {
    let document = parse_document_content(
        "---\n' name ': analyst\n' description ': 42\npermissionMode: readOnly\neffort: max\nignored: [a, b]\n---\nDo the task.\n",
    );
    assert!(document.frontmatter_error.is_none());
    let metadata = agent_metadata(&document).ok_or_else(|| io::Error::other("valid metadata"))?;
    assert_eq!(metadata.name, "analyst");
    assert_eq!(metadata.description, "42");
    let rendered = render_agent_toml(&document.body, &metadata, PROFILE)?;
    let parsed: TomlValue = toml::from_str(&rendered).map_err(io::Error::other)?;
    assert_eq!(parsed["name"].as_str(), Some("analyst"));
    assert_eq!(parsed["description"].as_str(), Some("42"));
    assert_eq!(parsed["sandbox_mode"].as_str(), Some("read-only"));
    assert_eq!(parsed["model_reasoning_effort"].as_str(), Some("xhigh"));
    assert_eq!(
        parsed["developer_instructions"].as_str(),
        Some("Do the task.")
    );
    Ok(())
}

#[test]
fn subagent_metadata_rejects_application_tag_hidden_by_alias() {
    let raw = "---\nname: reviewer\nhidden: &tagged !secret hidden\ndescription: *tagged\n---\nReview carefully.\n";
    let document = parse_document_content(raw);
    assert!(agent_metadata(&document).is_none(), "{raw}");
}
