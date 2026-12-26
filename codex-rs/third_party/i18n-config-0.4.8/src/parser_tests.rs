use super::*;
use pretty_assertions::assert_eq;
use tempfile::tempdir;

#[test]
fn maintained_parser_retains_fluent_and_gettext_configuration() {
    let config: I18nConfig = toml::from_str(
        r#"
fallback_language = "en-US"
subcrates = ["child"]

[fluent]
assets_dir = "translations"
domain = "example"

[gettext]
target_languages = ["zh-CN"]
output_dir = "locale"
"#,
    )
    .expect("parse the complete localization configuration");
    assert_eq!(config.fallback_language.to_string(), "en-US");
    assert_eq!(config.subcrates, vec![PathBuf::from("child")]);
    let fluent = config.fluent.expect("fluent configuration");
    assert_eq!(fluent.assets_dir, PathBuf::from("translations"));
    assert_eq!(fluent.domain.as_deref(), Some("example"));
    let gettext = config.gettext.expect("gettext configuration");
    assert_eq!(gettext.target_languages, vec!["zh-CN".to_string()]);
    assert_eq!(gettext.pot_dir(), PathBuf::from("locale/pot"));
    assert_eq!(gettext.po_dir(), PathBuf::from("locale/po"));
    assert_eq!(gettext.mo_dir(), PathBuf::from("locale/mo"));
    assert!(!gettext.extract_to_parent);
    assert!(!gettext.collate_extracted_subcrates);
    assert!(!gettext.use_fuzzy);
}

#[test]
fn crate_manifest_and_parent_localization_still_resolve() {
    let directory = tempfile::tempdir().expect("temporary crate directory");
    let child = directory.path().join("child");
    std::fs::create_dir(&child).expect("child crate");
    std::fs::write(
        directory.path().join("Cargo.toml"),
        "[package]\nname = \"parent\"\nversion = \"1.2.3\"\n",
    )
    .expect("parent manifest");
    std::fs::write(
        directory.path().join("i18n.toml"),
        "fallback_language = \"en-US\"\nsubcrates = [\"child\"]\n",
    )
    .expect("parent localization");
    std::fs::write(
        child.join("Cargo.toml"),
        "[package]\nname = \"child\"\nversion = \"2.3.4\"\n",
    )
    .expect("child manifest");
    let parent =
        Crate::from(directory.path(), /*parent*/ None, "i18n.toml").expect("parse parent crate");
    let child = Crate::from(child, Some(&parent), "i18n.toml").expect("parse child crate");
    assert_eq!(
        (&parent.name, &parent.version),
        (&"parent".to_string(), &"1.2.3".to_string())
    );
    assert_eq!(
        (&child.name, &child.version),
        (&"child".to_string(), &"2.3.4".to_string())
    );
    let (owner, config) = child
        .active_config()
        .expect("resolve owner")
        .expect("parent config");
    assert_eq!(owner.path, parent.path);
    assert_eq!(config.fallback_language.to_string(), "en-US");
    assert_eq!(child.find_parent().expect("find parent").name, "parent");
}

#[test]
fn invalid_toml_keeps_the_original_error_boundary_and_path() {
    let directory = tempfile::tempdir().expect("temporary configuration directory");
    let path = directory.path().join("i18n.toml");
    std::fs::write(&path, "fallback_language = [\n").expect("malformed fixture");
    match I18nConfig::from_file(&path) {
        Err(I18nConfigError::CannotDeserializeToml(observed_path, error)) => {
            assert_eq!(observed_path, path);
            assert!(!error.to_string().is_empty());
        }
        other => panic!(
            "malformed TOML did not preserve the parse boundary: {:?}",
            other
        ),
    }
}

#[test]
fn reads_crate_and_fluent_configuration_from_files() {
    let directory = tempdir().expect("create crate directory");
    std::fs::write(
        directory.path().join("Cargo.toml"),
        "[package]\nname = 'localized-app'\nversion = '0.4.0'\n",
    )
    .expect("write Cargo manifest");
    std::fs::write(
        directory.path().join("i18n.toml"),
        "fallback_language = 'en-US'\nsubcrates = ['child']\n[fluent]\nassets_dir = 'i18n/语言'\ndomain = 'messages'\n",
    )
    .expect("write Fluent configuration");

    let krate = Crate::from(directory.path(), /*parent*/ None, "i18n.toml")
        .expect("load crate and localization");
    let config = krate.config_or_err().expect("read active configuration");
    let fluent = config.fluent.as_ref().expect("read Fluent configuration");

    assert_eq!(
        (
            krate.name.as_str(),
            krate.version.as_str(),
            krate.module_name(),
            krate.path.as_path(),
            krate.config_file_path.as_path(),
            krate.parent.is_none(),
            config.fallback_language.to_string(),
            config.subcrates.clone(),
            config.gettext.is_none(),
            fluent.assets_dir.clone(),
            fluent.domain.clone(),
        ),
        (
            "localized-app",
            "0.4.0",
            "localized_app".to_string(),
            directory.path(),
            std::path::Path::new("i18n.toml"),
            true,
            "en-US".to_string(),
            vec![PathBuf::from("child")],
            true,
            PathBuf::from("i18n/语言"),
            Some("messages".to_string()),
        )
    );
}

#[test]
fn absent_localization_configuration_remains_optional() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempdir()?;
    std::fs::write(
        directory.path().join("Cargo.toml"),
        "[package]\nname = \"plain-app\"\nversion = \"0.1.0\"\n",
    )?;

    let krate = Crate::from(directory.path(), /*parent*/ None, "i18n.toml")?;
    assert!(krate.i18n_config.is_none());
    assert!(krate.active_config()?.is_none());
    assert!(matches!(
        krate.config_or_err(),
        Err(I18nConfigError::NoI18nConfig(_))
    ));
    Ok(())
}

#[test]
fn malformed_cargo_manifest_preserves_the_error_path() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempdir()?;
    let path = directory.path().join("Cargo.toml");
    for contents in [
        "[package]\nname = [\n",
        "[package]\nname = \"missing-version\"\n",
    ] {
        std::fs::write(&path, contents)?;
        match Crate::from(directory.path(), /*parent*/ None, "i18n.toml") {
            Err(I18nConfigError::CannotDeserializeToml(actual, error)) => {
                assert_eq!(actual, path);
                assert!(!error.to_string().is_empty());
            }
            other => panic!("expected a Cargo TOML parsing failure, got {:?}", other),
        }
    }
    Ok(())
}

#[test]
fn reads_gettext_options_and_default_output_paths() {
    let directory = tempdir().expect("create configuration directory");
    let path = directory.path().join("i18n.toml");
    std::fs::write(
        &path,
        "fallback_language = 'en'\n[gettext]\ntarget_languages = ['fr', 'zh-CN']\noutput_dir = 'locale'\nadd_location = 'file'\nuse_fuzzy = true\n",
    )
    .expect("write gettext configuration");

    let config = I18nConfig::from_file(&path).expect("read gettext configuration");
    let gettext = config.gettext.expect("read gettext settings");

    assert_eq!(
        (
            gettext.target_languages.clone(),
            gettext.pot_dir(),
            gettext.po_dir(),
            gettext.mo_dir(),
            gettext.add_location.to_str(),
            gettext.use_fuzzy,
            gettext.extract_to_parent,
        ),
        (
            vec!["fr".to_string(), "zh-CN".to_string()],
            PathBuf::from("locale/pot"),
            PathBuf::from("locale/po"),
            PathBuf::from("locale/mo"),
            "file",
            true,
            false,
        )
    );
}

#[test]
fn malformed_configuration_preserves_source_path_in_error() {
    let directory = tempdir().expect("create configuration directory");
    let path = directory.path().join("i18n.toml");
    for contents in [
        "fallback_language = [unterminated",
        "fallback_language = 'en'\nfallback_language = 'fr'\n",
        "[fluent]\nassets_dir = 'locales'\n",
        "fallback_language = 'en-US'\nsubcrates = 7\n",
        "fallback_language = \"not_a_language\"\n",
        "fallback_language = 42\n",
    ] {
        std::fs::write(&path, contents).expect("write invalid configuration");

        let error = I18nConfig::from_file(&path).expect_err("reject invalid TOML");

        match error {
            I18nConfigError::CannotDeserializeToml(actual, source) => {
                assert_eq!(actual, path);
                assert!(!source.to_string().is_empty());
            }
            other => panic!("unexpected parse error: {}", other),
        }
    }
}

#[test]
fn reads_crate_and_fluent_configuration_from_files_retained_fixture() {
    let directory = tempdir().expect("create crate directory");
    std::fs::write(
        directory.path().join("Cargo.toml"),
        "[package]\nname = 'localized-app'\nversion = '0.4.0'\n",
    )
    .expect("write Cargo manifest");
    std::fs::write(
        directory.path().join("i18n.toml"),
        "fallback_language = 'en-US'\nsubcrates = ['child']\n[fluent]\nassets_dir = 'i18n/语言'\ndomain = 'messages'\n",
    )
    .expect("write Fluent configuration");

    let krate = Crate::from(directory.path(), /*parent*/ None, "i18n.toml")
        .expect("load crate and localization");
    let config = krate.config_or_err().expect("read active configuration");
    let fluent = config.fluent.as_ref().expect("read Fluent configuration");

    assert_eq!(
        (
            krate.name.as_str(),
            krate.version.as_str(),
            krate.module_name(),
            config.fallback_language.to_string(),
            config.subcrates.clone(),
            fluent.assets_dir.clone(),
            fluent.domain.clone(),
        ),
        (
            "localized-app",
            "0.4.0",
            "localized_app".to_string(),
            "en-US".to_string(),
            vec![PathBuf::from("child")],
            PathBuf::from("i18n/语言"),
            Some("messages".to_string()),
        )
    );
}

#[test]
fn reads_gettext_options_and_default_output_paths_retained_fixture() {
    let directory = tempdir().expect("create configuration directory");
    let path = directory.path().join("i18n.toml");
    std::fs::write(
        &path,
        "fallback_language = 'en'\n[gettext]\ntarget_languages = ['fr', 'zh-CN']\noutput_dir = 'locale'\nadd_location = 'file'\nuse_fuzzy = true\n",
    )
    .expect("write gettext configuration");

    let config = I18nConfig::from_file(&path).expect("read gettext configuration");
    let gettext = config.gettext.expect("read gettext settings");

    assert_eq!(
        (
            gettext.target_languages.clone(),
            gettext.pot_dir(),
            gettext.po_dir(),
            gettext.mo_dir(),
            gettext.add_location.to_str(),
            gettext.use_fuzzy,
            gettext.extract_to_parent,
        ),
        (
            vec!["fr".to_string(), "zh-CN".to_string()],
            PathBuf::from("locale/pot"),
            PathBuf::from("locale/po"),
            PathBuf::from("locale/mo"),
            "file",
            true,
            false,
        )
    );
}

#[test]
fn malformed_configuration_preserves_source_path_in_error_retained_fixture() {
    let directory = tempdir().expect("create configuration directory");
    let path = directory.path().join("i18n.toml");
    for contents in [
        "fallback_language = [unterminated",
        "fallback_language = 'en'\nfallback_language = 'fr'\n",
    ] {
        std::fs::write(&path, contents).expect("write invalid configuration");

        let error = I18nConfig::from_file(&path).expect_err("reject invalid TOML");

        match error {
            I18nConfigError::CannotDeserializeToml(actual, source) => {
                assert_eq!(actual, path);
                assert!(!source.to_string().is_empty());
            }
            other => panic!("unexpected parse error: {other}"),
        }
    }
}

#[test]
fn parses_fluent_configuration_and_defaults() {
    let directory = tempdir().expect("temporary directory");
    let path = directory.path().join("i18n.toml");
    std::fs::write(
        &path,
        "fallback_language = \"en-US\"\n[fluent]\nassets_dir = \"i18n\"\n",
    )
    .expect("configuration");

    let config = I18nConfig::from_file(&path).expect("parse fluent configuration");

    assert_eq!(config.fallback_language.to_string(), "en-US");
    assert_eq!(config.subcrates, Vec::<PathBuf>::new());
    let fluent = config.fluent.expect("fluent");
    assert_eq!(fluent.assets_dir, PathBuf::from("i18n"));
    assert!(fluent.domain.is_none());
    assert!(config.gettext.is_none());
}

#[test]
fn reads_cargo_manifest_and_its_localization_profile() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempdir()?;
    std::fs::write(directory.path().join("Cargo.toml"), "[package]\nname = \"localized-crate\"\nversion = \"1.2.3\"\nedition = \"2021\"\n[dependencies]\nserde = \"1\"\n")?;
    std::fs::write(directory.path().join("custom.toml"), "fallback_language = \"de-DE\"\n[fluent]\nassets_dir = \"locales\"\ndomain = \"custom-domain\"\n")?;

    let crt = Crate::from(directory.path(), /*parent*/ None, "custom.toml")?;
    let config = crt.config_or_err()?;
    let fluent = config.fluent.as_ref().ok_or("missing fluent config")?;
    assert_eq!(
        (
            &crt.name,
            &crt.version,
            &crt.path,
            &crt.config_file_path,
            crt.parent.is_none(),
            crt.module_name(),
            config.fallback_language.to_string(),
            &fluent.assets_dir,
            fluent.domain.as_deref()
        ),
        (
            &"localized-crate".to_owned(),
            &"1.2.3".to_owned(),
            &directory.path().to_path_buf(),
            &PathBuf::from("custom.toml"),
            true,
            "localized_crate".to_owned(),
            "de-DE".to_owned(),
            &PathBuf::from("locales"),
            Some("custom-domain")
        ),
    );
    Ok(())
}

#[test]
fn preserves_gettext_defaults_and_overridden_paths() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempdir()?;
    let path = directory.path().join("i18n.toml");
    let required = "fallback_language = \"en\"\nsubcrates = [\"child\"]\n[gettext]\ntarget_languages = [\"fr\", \"de\"]\noutput_dir = \"translations\"\n";
    std::fs::write(&path, required)?;
    let config = I18nConfig::from_file(&path)?;
    assert_eq!(config.subcrates, vec![PathBuf::from("child")]);
    let gettext = config.gettext.ok_or("missing gettext config")?;
    assert_eq!(
        (
            gettext.target_languages.as_slice(),
            gettext.pot_dir(),
            gettext.po_dir(),
            gettext.mo_dir(),
            gettext.extract_to_parent,
            gettext.collate_extracted_subcrates,
            gettext.use_fuzzy,
            gettext.add_location.to_str(),
            gettext.copyright_holder,
            gettext.msgid_bugs_address,
            gettext.xtr
        ),
        (
            ["fr".to_owned(), "de".to_owned()].as_slice(),
            PathBuf::from("translations/pot"),
            PathBuf::from("translations/po"),
            PathBuf::from("translations/mo"),
            false,
            false,
            false,
            "full",
            None,
            None,
            None
        ),
    );

    std::fs::write(&path, format!("{required}pot_dir = \"pot-custom\"\npo_dir = \"po-custom\"\nmo_dir = \"mo-custom\"\nextract_to_parent = true\ncollate_extracted_subcrates = true\nuse_fuzzy = true\nadd_location = \"never\"\ncopyright_holder = \"Owner\"\nmsgid_bugs_address = \"bugs@example.invalid\"\nxtr = false\n"))?;
    let gettext = I18nConfig::from_file(&path)?
        .gettext
        .ok_or("missing gettext config")?;
    assert_eq!(
        (
            gettext.pot_dir(),
            gettext.po_dir(),
            gettext.mo_dir(),
            gettext.extract_to_parent,
            gettext.collate_extracted_subcrates,
            gettext.use_fuzzy,
            gettext.add_location.to_str(),
            gettext.copyright_holder,
            gettext.msgid_bugs_address,
            gettext.xtr
        ),
        (
            PathBuf::from("pot-custom"),
            PathBuf::from("po-custom"),
            PathBuf::from("mo-custom"),
            true,
            true,
            true,
            "never",
            Some("Owner".to_owned()),
            Some("bugs@example.invalid".to_owned()),
            Some(false)
        ),
    );
    Ok(())
}

#[test]
fn preserves_parent_config_selection() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempdir()?;
    let child_path = directory.path().join("child");
    std::fs::create_dir(&child_path)?;
    std::fs::write(
        directory.path().join("Cargo.toml"),
        "[package]\nname = \"parent\"\nversion = \"1.0.0\"\n",
    )?;
    std::fs::write(directory.path().join("i18n.toml"), "fallback_language = \"en-US\"\nsubcrates = [\"child\"]\n[gettext]\ntarget_languages = [\"fr\"]\noutput_dir = \"translations\"\ncollate_extracted_subcrates = true\n")?;
    std::fs::write(
        child_path.join("Cargo.toml"),
        "[package]\nname = \"child\"\nversion = \"2.0.0\"\n",
    )?;
    std::fs::write(child_path.join("i18n.toml"), "fallback_language = \"de\"\n[gettext]\ntarget_languages = [\"de\"]\noutput_dir = \"local\"\nextract_to_parent = true\n")?;
    let parent = Crate::from(directory.path(), /*parent*/ None, "i18n.toml")?;
    let child = Crate::from(child_path, Some(&parent), "i18n.toml")?;
    let (active_crate, active_config) = child.active_config()?.ok_or("missing active config")?;
    assert_eq!(
        (
            &active_crate.name,
            active_config.fallback_language.to_string(),
            child.collated_subcrate()
        ),
        (&"parent".to_owned(), "en-US".to_owned(), true),
    );
    Ok(())
}

#[test]
fn public_crate_loader_preserves_package_and_language_config() {
    let directory = tempfile::tempdir().unwrap();
    std::fs::write(
        directory.path().join("Cargo.toml"),
        "[package]\nname = \"sample-app\"\nversion = \"0.1.0\"\n",
    )
    .unwrap();
    std::fs::write(
        directory.path().join("i18n.toml"),
        r#"fallback_language = "en-US"
subcrates = ["tools"]
[fluent]
assets_dir = "i18n/assets"
domain = "messages"
[gettext]
target_languages = ["fr", "zh-CN"]
output_dir = "locale"
"#,
    )
    .unwrap();
    let loaded = Crate::from(directory.path(), /*parent*/ None, "i18n.toml").unwrap();
    assert_eq!(
        (&*loaded.name, &*loaded.version, loaded.module_name()),
        ("sample-app", "0.1.0", "sample_app".to_string()),
    );
    let config = loaded.config_or_err().unwrap();
    assert_eq!(config.fallback_language.to_string(), "en-US");
    assert_eq!(config.subcrates, [PathBuf::from("tools")]);
    let fluent = config.fluent.as_ref().unwrap();
    assert_eq!(
        (&fluent.assets_dir, fluent.domain.as_deref()),
        (&PathBuf::from("i18n/assets"), Some("messages")),
    );
    let gettext = loaded.gettext_config_or_err().unwrap();
    assert_eq!(gettext.target_languages, ["fr", "zh-CN"]);
    assert_eq!(gettext.pot_dir(), PathBuf::from("locale/pot"));
    assert_eq!(gettext.po_dir(), PathBuf::from("locale/po"));
    assert_eq!(gettext.mo_dir(), PathBuf::from("locale/mo"));
    assert!(!gettext.extract_to_parent);
    assert!(!gettext.collate_extracted_subcrates);
    assert!(!gettext.use_fuzzy);
    assert_eq!(gettext.add_location.to_str(), "full");
}
