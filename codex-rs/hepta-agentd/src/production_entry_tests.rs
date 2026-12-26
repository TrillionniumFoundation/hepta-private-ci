use std::ffi::OsString;
use std::os::unix::ffi::OsStringExt;

use pretty_assertions::assert_eq;

use super::PRODUCTION_FLAGS;
use super::ProfileFamily;
use super::select_profile;

fn arguments(values: &[&str]) -> Vec<OsString> {
    values.iter().map(OsString::from).collect()
}

#[test]
fn ordinary_arguments_do_not_select_original_capabilities() {
    let args = arguments(&["--authbus-trust-file", "/private/original"]);
    let before = args.clone();
    assert_eq!(
        select_profile(&args).expect("ordinary"),
        ProfileFamily::Ordinary
    );
    assert_eq!(args, before);
    assert_eq!(
        select_profile(&[]).expect("empty ordinary"),
        ProfileFamily::Ordinary
    );
}

#[test]
fn each_explicit_original_profile_selects_its_existing_factory() {
    for (profile, expected) in [
        ("notes-organ-v1", ProfileFamily::FiniteNotes),
        ("android", ProfileFamily::Original),
        ("notes", ProfileFamily::Original),
        ("desktop", ProfileFamily::Original),
        ("q24-initial", ProfileFamily::Original),
        ("q24-post-a", ProfileFamily::Original),
    ] {
        let args = arguments(&["--root-production-profile", profile]);
        assert_eq!(select_profile(&args).expect("explicit family"), expected);
    }
}

#[test]
fn every_declared_production_right_requires_an_explicit_profile() {
    for flag in PRODUCTION_FLAGS {
        if flag != "--root-production-profile" {
            assert!(
                select_profile(&arguments(&[flag, "unadopted"])).is_err(),
                "{flag}"
            );
        }
    }
}

#[test]
fn repeated_profile_is_rejected_even_when_values_match() {
    for second in ["notes-organ-v1", "q24-initial"] {
        assert!(
            select_profile(&arguments(&[
                "--root-production-profile",
                "notes-organ-v1",
                "--root-production-profile",
                second,
            ]))
            .is_err()
        );
    }
}

#[test]
fn missing_unknown_and_non_utf8_profiles_are_rejected() {
    assert!(select_profile(&arguments(&["--root-production-profile"])).is_err());
    assert!(select_profile(&arguments(&["--root-production-profile", "unknown"])).is_err());
    assert!(
        select_profile(&[
            OsString::from("--root-production-profile"),
            OsString::from_vec(vec![0xff]),
        ])
        .is_err()
    );
}

#[test]
fn finite_notes_digest_cannot_enter_another_original_factory() {
    for profile in ["android", "notes", "desktop", "q24-initial", "q24-post-a"] {
        assert!(
            select_profile(&arguments(&[
                "--root-production-profile",
                profile,
                "--notes-objective-profile-digest",
                "unadopted",
            ]))
            .is_err(),
            "{profile}"
        );
    }
}

#[test]
fn a_flag_shaped_value_does_not_select_production() {
    let args = arguments(&["--authbus-trust-file", "--root-production-profile"]);
    assert_eq!(
        select_profile(&args).expect("ordinary value"),
        ProfileFamily::Ordinary
    );
}

#[test]
fn profile_dispatch_does_not_consume_the_original_arguments() {
    let args = arguments(&[
        "--root-production-profile",
        "q24-initial",
        "--root-production-handoff-fd",
        "41",
        "--q24-initial-deployment-fd",
        "42",
    ]);
    let before = args.clone();
    assert_eq!(
        select_profile(&args).expect("original"),
        ProfileFamily::Original
    );
    assert_eq!(args, before);
}
