use super::*;
use pretty_assertions::assert_eq;

const PROFILE: RewriteProfile = RewriteProfile::new("CLAUDE.md", &[]);

#[test]
fn unsupported_tags_on_consumed_fields_refuse_real_import_without_targets() -> io::Result<()> {
    let root = tempfile::TempDir::new()?;
    let source = root.path().join("agents");
    let target = root.path().join("target");
    fs::create_dir_all(&source)?;
    for (index, raw) in [
        "name: !unreviewed analyst\ndescription: Review",
        "name: analyst\ndescription: !unreviewed Review",
        "name: analyst\ndescription: Review\npermissionMode: !unreviewed readOnly",
        "name: analyst\ndescription: Review\neffort: !unreviewed max",
        "name: analyst\ndescription: Review\n' permissionMode\u{00a0}': !unreviewed readOnly",
        "name: analyst\ndescription: Review\n' effort ': !unreviewed max",
        "name: analyst\ndescription: Review\nextension: &mode !unreviewed readOnly\npermissionMode: *mode",
        "name: analyst\ndescription: Review\nextension: &effort !unreviewed max\neffort: *effort",
        "name: analyst\ndescription: Review\npermissionMode: !unreviewed null",
        "name: analyst\ndescription: Review\neffort: !unreviewed [max]",
    ]
    .into_iter()
    .enumerate()
    {
        let content = format!("---\n{raw}\n---\nKeep the original instructions.\n");
        let document = parse_document_content(&content);
        assert!(document.frontmatter_error.is_some(), "{raw}");
        assert!(document.frontmatter.is_empty(), "{raw}");
        assert!(agent_metadata(&document).is_none(), "{raw}");
        fs::write(source.join(format!("invalid-{index}.md")), content)?;
    }

    assert_eq!(count_missing_subagents(&source, &target)?, 0);
    assert_eq!(
        missing_subagent_names(&source, &target)?,
        Vec::<String>::new()
    );
    assert_eq!(
        import_subagents_with_rewrite_profile(&source, &target, PROFILE)?,
        Vec::<String>::new(),
    );
    let targets = fs::read_dir(&target)?.collect::<io::Result<Vec<_>>>()?;
    assert!(targets.is_empty());
    Ok(())
}

#[test]
fn compatible_root_standard_and_extension_tags_reach_the_real_import() -> io::Result<()> {
    let root = tempfile::TempDir::new()?;
    let source = root.path().join("agents");
    let target = root.path().join("target");
    fs::create_dir_all(&source)?;
    let cases = [
        (
            "application-root",
            "!root\n!key name: application-root\ndescription: Compatible metadata\npermissionMode: readOnly\neffort: max",
        ),
        (
            "extension-tags",
            "name: extension-tags\ndescription: Compatible metadata\npermissionMode: readOnly\neffort: max\nextension: &extension !custom hidden\ncopy: *extension",
        ),
        (
            "standard-tags",
            "!!map\nname: !!str standard-tags\ndescription: !!str Compatible metadata\npermissionMode: !!str readOnly\neffort: !!str max",
        ),
    ];
    for (name, raw) in cases {
        let content = format!("---\n{raw}\n---\nKeep the original instructions.\n");
        let document = parse_document_content(&content);
        assert!(document.frontmatter_error.is_none(), "{raw}");
        assert!(agent_metadata(&document).is_some(), "{raw}");
        fs::write(source.join(format!("{name}.md")), content)?;
    }

    let expected_names = cases
        .iter()
        .map(|(name, _)| name.to_string())
        .collect::<Vec<_>>();
    assert_eq!(count_missing_subagents(&source, &target)?, cases.len());
    assert_eq!(missing_subagent_names(&source, &target)?, expected_names);
    assert_eq!(
        import_subagents_with_rewrite_profile(&source, &target, PROFILE)?,
        expected_names,
    );
    for (name, _) in cases {
        let installed = fs::read_to_string(target.join(format!("{name}.toml")))?;
        let actual: TomlValue = toml::from_str(&installed).map_err(io::Error::other)?;
        let expected = TomlValue::Table(
            [
                ("name", name),
                ("description", "Compatible metadata"),
                ("sandbox_mode", "read-only"),
                ("model_reasoning_effort", "xhigh"),
                ("developer_instructions", "Keep the original instructions."),
            ]
            .into_iter()
            .map(|(key, value)| (key.to_string(), TomlValue::String(value.to_string())))
            .collect(),
        );
        assert_eq!(actual, expected);
    }
    Ok(())
}

#[test]
fn generic_scalar_projection_keeps_tags_distinct_before_import_admission() {
    for (raw, expected) in [
        (
            "name: analyst\ndescription: !unreviewed tagged",
            vec![
                ("name".to_string(), Some("analyst".to_string())),
                ("description".to_string(), None),
            ],
        ),
        (
            "name: !unreviewed analyst\ndescription: Review",
            vec![
                ("name".to_string(), None),
                ("description".to_string(), Some("Review".to_string())),
            ],
        ),
    ] {
        let projected = codex_utils_yaml::scalar_mapping(raw);
        assert!(projected.is_ok(), "{raw}");
        assert_eq!(projected.expect("valid generic projection"), Some(expected));
        let document = parse_document_content(&format!("---\n{raw}\n---\nBody.\n"));
        assert!(agent_metadata(&document).is_none(), "{raw}");
    }
}
