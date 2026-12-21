use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn utf8_prefix_stops_at_a_complete_character() {
    for (contents, limit, expected) in [
        ("a€z", 2, Some("a")),
        ("a€z", 3, Some("a")),
        ("a€z", 4, Some("a€")),
        ("a€z", 5, Some("a€z")),
        ("€z", 2, None),
    ] {
        let tmp = tempfile::tempdir().expect("tempdir");
        fs::write(tmp.path().join("AGENTS.md"), contents).expect("write project doc");
        let config = make_config(&tmp, limit, /*instructions*/ None).await;

        let loaded = load_agents_md(&config).await;

        assert_eq!(
            loaded,
            expected.map(|contents| LoadedAgentsMd {
                user_instructions: None,
                entries: vec![InstructionEntry {
                    contents: contents.to_string(),
                    provenance: project_provenance(tmp.abs().join("AGENTS.md"), tmp.abs()),
                }],
            }),
            "contents={contents:?}, limit={limit}"
        );
    }
}

#[tokio::test]
async fn lossy_replacements_count_toward_the_byte_budget() {
    let tmp = tempfile::tempdir().expect("tempdir");
    fs::write(tmp.path().join("AGENTS.md"), b"a\xFFb").expect("write project doc");

    for (limit, expected) in [(2, "a"), (3, "a"), (4, "a\u{FFFD}"), (5, "a\u{FFFD}b")] {
        let config = make_config(&tmp, limit, /*instructions*/ None).await;

        let loaded = load_agents_md(&config).await.expect("project doc");

        assert_eq!(
            loaded,
            LoadedAgentsMd {
                user_instructions: None,
                entries: vec![InstructionEntry {
                    contents: expected.to_string(),
                    provenance: project_provenance(tmp.abs().join("AGENTS.md"), tmp.abs()),
                }],
            },
            "limit={limit}"
        );
    }
}

#[tokio::test]
async fn hierarchical_docs_share_the_decoded_byte_budget() {
    let repo = tempfile::tempdir().expect("tempdir");
    fs::write(repo.path().join(".git"), "").expect("write root marker");
    fs::write(repo.path().join("AGENTS.md"), b"r\xFF").expect("write root doc");
    let nested = repo.path().join("nested");
    fs::create_dir(&nested).expect("create nested directory");
    fs::write(nested.join("AGENTS.md"), "xyé").expect("write nested doc");
    let mut config = make_config(&repo, /*limit*/ 5, Some("host guidance")).await;
    config.cwd = nested.abs();

    let loaded = load_agents_md(&config).await.expect("instructions");

    assert_eq!(
        loaded,
        LoadedAgentsMd {
            user_instructions: config.user_instructions.clone(),
            entries: vec![
                InstructionEntry {
                    contents: "r\u{FFFD}".to_string(),
                    provenance: project_provenance(repo.abs().join("AGENTS.md"), nested.abs()),
                },
                InstructionEntry {
                    contents: "x".to_string(),
                    provenance: project_provenance(nested.abs().join("AGENTS.md"), nested.abs()),
                },
            ],
        }
    );
    assert_eq!(
        loaded.text(),
        format!("host guidance{AGENTS_MD_SEPARATOR}r\u{FFFD}\n\nx")
    );
}

#[tokio::test]
async fn environments_share_the_decoded_byte_budget() {
    let primary = tempfile::tempdir().expect("primary tempdir");
    let secondary = tempfile::tempdir().expect("secondary tempdir");
    fs::write(primary.path().join("AGENTS.md"), b"\xFF").expect("write primary doc");
    fs::write(secondary.path().join("AGENTS.md"), "abc").expect("write secondary doc");
    let config = make_config(&primary, /*limit*/ 4, /*instructions*/ None).await;
    let environments = resolved_local_environments([
        ("primary", primary.abs()),
        ("secondary", secondary.abs()),
    ]);

    let loaded = load_project_instructions(
        &config.config,
        config.user_instructions.clone(),
        &environments,
        WindowsSandboxLevel::Disabled,
    )
    .await
    .expect("project instructions should load")
    .expect("instructions");

    assert_eq!(
        loaded,
        LoadedAgentsMd {
            user_instructions: None,
            entries: vec![
                InstructionEntry {
                    contents: "\u{FFFD}".to_string(),
                    provenance: InstructionProvenance::Project {
                        source_path: PathUri::from_abs_path(&primary.abs().join("AGENTS.md")),
                        environment_id: "primary".to_string(),
                        cwd: PathUri::from_abs_path(&primary.abs()),
                    },
                },
                InstructionEntry {
                    contents: "a".to_string(),
                    provenance: InstructionProvenance::Project {
                        source_path: PathUri::from_abs_path(&secondary.abs().join("AGENTS.md")),
                        environment_id: "secondary".to_string(),
                        cwd: PathUri::from_abs_path(&secondary.abs()),
                    },
                },
            ],
        }
    );
    assert_eq!(
        loaded.text(),
        format!(
            "for `primary` with root {}\n\n\u{FFFD}\n\nfor `secondary` with root {}\n\na",
            primary.path().display(),
            secondary.path().display()
        )
    );
}

#[tokio::test]
async fn zero_byte_budget_keeps_host_instructions_without_project_docs() {
    let tmp = tempfile::tempdir().expect("tempdir");
    fs::write(tmp.path().join("AGENTS.md"), b"\xFF project").expect("write project doc");
    let config = make_config(&tmp, /*limit*/ 0, Some("host guidance")).await;

    let loaded = load_agents_md(&config).await.expect("host instructions");

    assert_eq!(
        loaded,
        LoadedAgentsMd {
            user_instructions: config.user_instructions.clone(),
            entries: Vec::new(),
        }
    );
    assert_eq!(loaded.text(), "host guidance");
}
