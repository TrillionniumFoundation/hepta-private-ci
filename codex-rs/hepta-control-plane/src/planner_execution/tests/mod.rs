#![cfg(unix)]

use pretty_assertions::assert_eq;

include!("fixtures.rs");
include!("cases.rs");
include!("recovery_cases.rs");

#[path = "storage_tests.rs"]
mod storage_tests;
