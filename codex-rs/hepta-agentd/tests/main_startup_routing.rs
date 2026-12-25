#![cfg(target_os = "linux")]

#[path = "../src/main_startup_route.rs"]
mod route;

use std::ffi::OsString;

use route::StartupRoute;
use route::select_route;

fn args(values: &[&str]) -> Vec<OsString> {
    values.iter().map(OsString::from).collect()
}

#[test]
fn ordinary_and_current_notes_keep_the_current_startup_owner() {
    assert_eq!(select_route(&[]), Ok(StartupRoute::Current));
    assert_eq!(
        select_route(&args(&[
            "--native-memory-bootstrap",
            "--root-production-profile",
            "--native-memory-bootstrap-digest",
            "descriptor-digest",
        ])),
        Ok(StartupRoute::Current),
    );
    assert_eq!(
        select_route(&args(&[
            "--root-production-profile",
            "notes-organ-v1",
            "--notes-objective-profile-digest",
            "objective-digest",
        ])),
        Ok(StartupRoute::Current),
    );
}

#[test]
fn existing_original_profiles_and_their_exclusive_flags_select_original_parser() {
    for profile in ["android", "notes", "desktop", "q24-initial", "q24-post-a"] {
        assert_eq!(
            select_route(&args(&["--root-production-profile", profile])),
            Ok(StartupRoute::Original),
        );
    }
    for flag in route::ORIGINAL_ONLY_FLAGS {
        assert_eq!(
            select_route(&args(&[flag, "not-adopted-by-routing"])),
            Ok(StartupRoute::Original),
        );
    }
}

#[test]
fn mixed_notes_domains_and_duplicate_or_missing_profile_fail_before_dispatch() {
    for flag in route::ORIGINAL_ONLY_FLAGS {
        assert_eq!(
            select_route(&args(&[
                "--root-production-profile",
                "notes-organ-v1",
                flag,
                "not-adopted-by-routing",
            ])),
            Err("finite Notes and original production inputs cannot be combined"),
        );
    }
    for profile in ["android", "notes", "desktop", "q24-initial", "q24-post-a"] {
        assert_eq!(
            select_route(&args(&[
                "--root-production-profile",
                profile,
                "--notes-objective-profile-digest",
                "objective-digest",
            ])),
            Err("finite Notes and original production inputs cannot be combined"),
        );
    }
    assert_eq!(
        select_route(&args(&[
            "--root-production-app-server-fd",
            "not-adopted-by-routing",
            "--notes-objective-profile-digest",
            "objective-digest",
        ])),
        Err("finite Notes and original production inputs cannot be combined"),
    );
    assert_eq!(
        select_route(&args(&[
            "--root-production-profile",
            "notes-organ-v1",
            "--root-production-profile",
            "notes",
        ])),
        Err("duplicate root production profile"),
    );
    assert_eq!(
        select_route(&args(&["--root-production-profile"])),
        Err("root production profile requires a value"),
    );
}
