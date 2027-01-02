use pretty_assertions::assert_eq;

use super::*;

#[test]
fn gaussian_pure_profile_has_an_explicit_local_purpose() {
    for (value, expected) in [
        ("fresh-transition", GaussianLocalPurpose::FreshTransition),
        (
            "deterministic-replay",
            GaussianLocalPurpose::DeterministicReplay,
        ),
    ] {
        let actual = parse(
            [
                "--profile",
                "gaussian-pairwise-frame-v1",
                "--local-purpose",
                value,
            ]
            .map(str::to_owned),
        )
        .unwrap();
        assert_eq!(actual, Invocation::GaussianPairwise(expected));
    }
}

#[test]
fn gaussian_pure_profile_cannot_mix_owner_configuration_or_unknown_flags() {
    for suffix in [
        vec![],
        vec!["--local-purpose", "unknown"],
        vec![
            "--local-purpose",
            "fresh-transition",
            "--journal",
            "/tmp/must-not-open",
        ],
        vec![
            "--local-purpose",
            "fresh-transition",
            "--profile",
            "native-app-server",
        ],
    ] {
        let mut input = vec!["--profile", "gaussian-pairwise-frame-v1"];
        input.extend(suffix);
        assert!(parse(input.into_iter().map(str::to_owned)).is_err());
    }
}
