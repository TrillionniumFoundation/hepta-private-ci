//! Real local journal qualification for the default population binary owner.

use crate::models::Context;
use crate::models::Result;
use crate::route;
use crate::store::Command;
use crate::store::Store;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use serde_json::Value;
use serde_json::json;
use std::fs;
use std::path::PathBuf;

#[derive(Clone, Copy)]
enum RouteProfile {
    Individual,
    Atomic,
}

struct Fixture {
    root: tempfile::TempDir,
    model: PathBuf,
    matrix_sha256: String,
    input: Vec<i8>,
}

impl Fixture {
    fn new() -> Result<Self> {
        let root = tempfile::tempdir()?;
        let model = root.path().join("model");
        fs::create_dir(&model)?;
        let mut input = vec![0_i8; 257];
        for row in [0, 64, 128, 192, 256] {
            input[row] = 8;
        }
        let mut fixture = Self {
            root,
            model: model.canonicalize()?,
            matrix_sha256: String::new(),
            input,
        };
        fixture.write_matrix(/*first_bias*/ 5)?;
        Ok(fixture)
    }

    fn journal(&self) -> PathBuf {
        self.root.path().join("population.jsonl")
    }

    fn context(&self) -> Context {
        Context {
            principal_id: "fixture-principal".to_string(),
            scope_id: "fixture-scope".to_string(),
        }
    }

    fn write_matrix(&mut self, first_bias: i16) -> Result<()> {
        let mut bytes = vec![0_u8; 257 * 3 * 2];
        for (row, weights) in [
            (0, [1_i16, 0, -1]),
            (64, [2, 0, -2]),
            (128, [3, 0, -3]),
            (192, [4, 0, -4]),
            (256, [first_bias, 1, -5]),
        ] {
            for (column, weight) in weights.into_iter().enumerate() {
                let start = 2 * (3 * row + column);
                bytes[start..start + 2].copy_from_slice(&weight.to_le_bytes());
            }
        }
        fs::write(self.model.join("current.i16le"), &bytes)?;
        self.matrix_sha256 = Digest32::of_bytes(&bytes).to_string();
        Ok(())
    }

    fn call(&self, request: &str, command: Value, profile: RouteProfile) -> Result<Value> {
        let (schema, grouped) = match profile {
            RouteProfile::Individual => ("hepta.native-module-route.v1", false),
            RouteProfile::Atomic => ("hepta.native-module-route.v2", true),
        };
        let bytes = serde_json::to_vec(&json!({
            "schema": schema,
            "context": self.context(),
            "request_id": request,
            "command": command,
        }))?;
        route::run(&self.journal(), &bytes, grouped)
    }

    fn install(
        &self,
        request: &str,
        operation: &str,
        expected: Option<&str>,
        profile: RouteProfile,
    ) -> Result<Value> {
        self.call(
            request,
            json!({
                "operation": "install_and_evaluate",
                "operation_id": operation,
                "expected_selection": expected,
                "model_directory": self.model,
                "matrix_sha256": self.matrix_sha256,
                "input_i8": self.input,
            }),
            profile,
        )
    }

    fn evaluate(&self, request: &str, selection: &str, profile: RouteProfile) -> Result<Value> {
        self.call(
            request,
            json!({
                "operation": "evaluate_current",
                "selection_digest": selection,
                "input_i8": self.input,
            }),
            profile,
        )
    }

    fn reopen(&self, request: &str, selection: &str) -> Result<Value> {
        self.call(
            request,
            json!({"operation": "reopen", "selection_digest": selection}),
            RouteProfile::Atomic,
        )
    }
}

fn selection(result: &Value) -> Result<&str> {
    result["selection"]["selection_digest"]
        .as_str()
        .ok_or_else(|| "missing selection digest".into())
}

fn frames(bytes: &[u8]) -> Result<Vec<Value>> {
    assert_eq!(bytes.last(), Some(&b'\n'));
    let mut frames = Vec::new();
    for line in bytes
        .split(|byte| *byte == b'\n')
        .filter(|line| !line.is_empty())
    {
        frames.push(serde_json::from_slice(line)?);
    }
    Ok(frames)
}

#[test]
fn atomic_install_commits_one_complete_group_and_replays_without_writing() -> Result<()> {
    let fixture = Fixture::new()?;
    let installed = fixture.install(
        "first",
        "install-first",
        /*expected*/ None,
        RouteProfile::Atomic,
    )?;
    assert_eq!(installed["schema"], "hepta.native-module-route.v2");
    assert_eq!(installed["scores"], json!([120, 8, -120]));
    assert_eq!(installed["choice"], "M00");
    assert_eq!(installed["parts"].as_array().map(Vec::len), Some(4));
    let before = fs::read(fixture.journal())?;
    let journal = frames(&before)?;
    assert_eq!(journal.len(), 1);
    assert_eq!(
        journal[0]["schema"],
        "hepta.native-population.module-group.v2"
    );
    assert_eq!(journal[0]["mutations"].as_array().map(Vec::len), Some(5));
    assert_eq!(journal[0]["mutations"][0]["operation"], "install");
    for part in 0..4 {
        assert_eq!(journal[0]["mutations"][part + 1]["operation"], "open");
        assert_eq!(
            journal[0]["mutations"][part + 1]["request_id"],
            format!("first-{part}")
        );
    }
    for _ in 0..2 {
        assert_eq!(fixture.reopen("first", selection(&installed)?)?, installed);
        assert_eq!(
            fixture.install(
                "first",
                "install-first",
                /*expected*/ None,
                RouteProfile::Atomic
            )?,
            installed
        );
        assert_eq!(fs::read(fixture.journal())?, before);
    }
    Ok(())
}

#[test]
fn atomic_route_appends_one_group_after_a_v1_prefix() -> Result<()> {
    let fixture = Fixture::new()?;
    let legacy = fixture.install(
        "legacy",
        "install-first",
        /*expected*/ None,
        RouteProfile::Individual,
    )?;
    let before = fs::read(fixture.journal())?;
    assert_eq!(frames(&before)?.len(), 5);
    let installed = fixture.evaluate("next", selection(&legacy)?, RouteProfile::Atomic)?;
    let after = fs::read(fixture.journal())?;
    assert!(after.starts_with(&before));
    let journal = frames(&after)?;
    assert_eq!(journal.len(), 6);
    assert_eq!(journal[5]["mutations"].as_array().map(Vec::len), Some(4));
    assert_eq!(installed["selection"], legacy["selection"]);
    assert_eq!(installed["scores"], legacy["scores"]);
    assert_eq!(fixture.reopen("next", selection(&legacy)?)?, installed);
    assert_eq!(
        fixture.reopen("legacy", selection(&legacy)?)?["parts"],
        legacy["parts"]
    );
    assert!(Store::open(&fixture.journal()).is_err());
    assert_eq!(fs::read(fixture.journal())?, after);
    Ok(())
}

#[test]
fn partial_v1_children_and_late_input_conflicts_leave_no_partial_group() -> Result<()> {
    for (existing_part, conflict, expected_error) in [
        (0, false, "expected a complete four-part route"),
        (3, true, "request input conflict"),
    ] {
        let fixture = Fixture::new()?;
        let installed = fixture.install(
            "legacy",
            "install-first",
            /*expected*/ None,
            RouteProfile::Individual,
        )?;
        let mut input_q24 = fixture.input[existing_part * 64..(existing_part + 1) * 64]
            .iter()
            .map(|value| i64::from(*value) << 21)
            .collect::<Vec<_>>();
        if conflict {
            input_q24[0] = 0;
        }
        let existing_id = format!("partial-{existing_part}");
        let retained = {
            let mut store = Store::open(&fixture.journal())?;
            store.execute(Command::Open {
                request_id: existing_id.clone(),
                context: fixture.context(),
                input_q24,
            })?
        };
        let before = fs::read(fixture.journal())?;
        let error = fixture
            .evaluate("partial", selection(&installed)?, RouteProfile::Atomic)
            .err()
            .ok_or("partial group unexpectedly succeeded")?;
        assert_eq!(error.to_string(), expected_error);
        assert_eq!(fs::read(fixture.journal())?, before);
        let mut store = Store::open(&fixture.journal())?;
        assert_eq!(
            store.execute(Command::Session {
                request_id: existing_id,
                context: fixture.context(),
            })?,
            retained
        );
        for part in 0..4 {
            if part != existing_part {
                assert!(
                    store
                        .execute(Command::Session {
                            request_id: format!("partial-{part}"),
                            context: fixture.context(),
                        })
                        .is_err()
                );
            }
        }
        assert_eq!(
            store.execute(Command::Current)?["selection"],
            installed["selection"]
        );
        drop(store);
        assert_eq!(fs::read(fixture.journal())?, before);
    }
    Ok(())
}

#[test]
fn failed_route_discards_its_private_install_and_keeps_the_operation_available() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let installed = fixture.install(
        "first",
        "install-first",
        /*expected*/ None,
        RouteProfile::Atomic,
    )?;
    let selected = selection(&installed)?.to_owned();
    let before = fs::read(fixture.journal())?;
    fixture.write_matrix(/*first_bias*/ 6)?;
    let error = fixture
        .install(
            "first",
            "install-second",
            Some(&selected),
            RouteProfile::Atomic,
        )
        .err()
        .ok_or("conflicting retained session unexpectedly accepted a new install")?;
    assert_eq!(error.to_string(), "expected pinned module session");
    assert_eq!(fs::read(fixture.journal())?, before);
    assert_eq!(fixture.reopen("first", &selected)?, installed);
    let next = fixture.install(
        "second",
        "install-second",
        Some(&selected),
        RouteProfile::Atomic,
    )?;
    assert_ne!(next["selection"], installed["selection"]);
    assert_eq!(next["scores"], json!([128, 8, -120]));
    let after = fs::read(fixture.journal())?;
    assert!(after.starts_with(&before));
    assert_eq!(frames(&after)?.len(), 2);
    assert_eq!(fixture.reopen("second", selection(&next)?)?, next);
    assert_eq!(fixture.reopen("first", &selected)?, installed);
    assert_eq!(fs::read(fixture.journal())?, after);
    Ok(())
}
