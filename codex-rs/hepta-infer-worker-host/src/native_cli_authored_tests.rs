//! Both authored operations are explicit and preserve a complete pinned intent.
use super::super::cli::AuthoredOperation;
use super::super::cli::Invocation;
use super::super::cli::parse;

// Windows absolute paths require a drive as well as a root.
const ABSOLUTE_PUBLICATION_CONFIG: &str = if cfg!(windows) {
    r"C:\hepta-qualification\authored.json"
} else {
    "/tmp/authored.json"
};

#[test]
fn authored_cli_profiles_are_explicit_and_cannot_mix_with_query_or_model_dispatch() {
    for (profile, expected) in [
        ("hcsn-authored-publication", AuthoredOperation::Publish),
        (
            "hcsn-authored-publication-history",
            AuthoredOperation::Historical,
        ),
    ] {
        let args = vec![
            "--profile".into(),
            profile.into(),
            "--publication-config".into(),
            ABSOLUTE_PUBLICATION_CONFIG.into(),
            "--publication-config-digest".into(),
            "01".repeat(32),
        ];
        let Invocation::Authored(options) = parse(args.clone()).expect("explicit pinned operation")
        else {
            panic!("authored profile");
        };
        assert_eq!(options.operation, expected);
        for extra in [
            vec!["--model", "provider"],
            vec!["--state", "3"],
            vec!["--profile", "hcsn-lattice-query"],
            vec!["--profile", "hcsn-authored-publication-history"],
            vec!["--publication-config", ABSOLUTE_PUBLICATION_CONFIG],
        ] {
            let mut changed = args.clone();
            changed.extend(extra.into_iter().map(str::to_owned));
            assert!(parse(changed).is_err());
        }
        let mut changed = args.clone();
        changed[3] = "relative.json".into();
        assert!(parse(changed).is_err());
        let mut changed = args.clone();
        changed[5] = "00".repeat(32);
        assert!(parse(changed).is_err());
        assert!(parse(args[..4].to_vec()).is_err());
    }
}
