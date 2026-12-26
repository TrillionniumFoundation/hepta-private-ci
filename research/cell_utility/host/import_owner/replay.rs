#[path = "../app-server/src/external_agent_migration/session_observation.rs"]
mod api;
mod owner;

use api::{
    ExternalSessionObservationHost, ExternalSessionObservationRevision,
    SessionObservationImportContext, prepare_session_import,
};
use codex_app_server_protocol::RequestId;
use codex_external_agent_migration::sessions::{
    ExternalAgentSessionMigration, SessionMetadataMode,
};
use owner::{Completion, Last, SessionCell, View};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::sync::Arc;
use std::time::Duration;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let root = tempfile::tempdir()?;
    let home = root.path().canonicalize()?;
    let path = home.join("synthetic.jsonl");
    let session = ExternalAgentSessionMigration {
        path: path.clone(),
        cwd: home.clone(),
        title: None,
    };
    let message = |payload: serde_json::Value| {
        json!({"type":"assistant","timestamp":"2026-12-05T12:00:00Z",
        "message":{"content":payload}})
    };
    let tool =
        |id: &str| message(json!([{"type":"tool_use","id":id,"name":"example","input":{"x":1}}]));
    let rows = [
        json!({"type":"user","timestamp":"2026-12-05T12:00:00Z","cwd":home,
        "uuid":"local-user","message":{"content":"synthetic request"}}),
        tool("a"),
        message(json!("example")),
        tool("b"),
        message(json!("end")),
    ];
    let raw = rows.iter().map(|r| format!("{r}\n")).collect::<String>();
    std::fs::write(&path, &raw)?;
    let grant = |data: &str, view, ttl| {
        SessionCell::new(
            home.clone(),
            session.clone(),
            path.clone(),
            ExternalSessionObservationRevision {
                content_sha256: Sha256::digest(data.as_bytes()).into(),
                source_bytes: data.len() as u64,
                display_timestamp_fallback: None,
            },
            ttl,
            view,
        )
        .map(Arc::new)
    };
    let import = |cell: &Arc<SessionCell>, id: &str, mode| {
        let host = ExternalSessionObservationHost::new(cell.clone());
        let ctx = SessionObservationImportContext {
            import_id: id.to_owned(),
            connection_id: 7,
            request_id: RequestId::Integer(3),
        };
        prepare_session_import(&home, session.clone(), mode, ctx, Some(&host))
    };
    let ttl = Duration::from_secs(60);
    let observe = View::ObserveAndHoldKinds;
    let run = |owner: &Arc<SessionCell>| import(owner, "run", SessionMetadataMode::Embedded);
    let learn = Completion::AcceptedAndApprovedForLearning;
    let cell = grant(&raw, observe, ttl)?;
    let pending = run(&cell)?.ok_or("no pending display")?;
    assert_eq!(
        pending.source_content_sha256,
        format!("{:x}", Sha256::digest(raw.as_bytes()))
    );
    assert!(cell.tool_share(Last::Text).is_err());
    assert!(run(&cell).is_err());
    assert_eq!(cell.complete("run", learn)?, 4);
    assert_eq!(cell.tool_share(Last::Start)?, (2, 3));
    assert_eq!(cell.tool_share(Last::Text)?, (2, 3));
    assert_eq!(cell.tool_share(Last::Tool)?, (1, 4));
    assert!(cell.complete("run", learn).is_err());
    cell.withdraw();
    assert!(cell.tool_share(Last::Tool).is_err());
    assert!(run(&cell).is_err());

    let display = grant(&raw, View::DisplayOnly, ttl)?;
    assert!(run(&display)?.is_some());
    assert!(display.complete("run", learn).is_err());
    for no in [Completion::Rejected, Completion::AcceptedWithoutLearning] {
        let cell = grant(&raw, observe, ttl)?;
        assert!(run(&cell)?.is_some());
        assert_eq!(cell.complete("run", no)?, 0);
        assert!(cell.complete("run", learn).is_err());
        assert!(cell.tool_share(Last::Start).is_err());
    }
    let early = grant(&raw, observe, ttl)?;
    early.withdraw();
    assert!(run(&early).is_err());
    let late = grant(&raw, observe, ttl)?;
    assert!(run(&late)?.is_some());
    late.withdraw();
    assert!(late.complete("run", learn).is_err());
    let mismatched = grant(&raw, observe, ttl)?;
    assert!(run(&mismatched)?.is_some());
    assert!(mismatched.complete("other", learn).is_err());
    assert!(mismatched.complete("run", learn).is_err());
    assert!(grant(&raw, observe, Duration::ZERO).is_err());
    assert!(grant(&raw, observe, Duration::from_secs(901)).is_err());
    assert!(
        import(
            &grant(&raw, observe, ttl)?,
            "",
            SessionMetadataMode::Embedded
        )
        .is_err()
    );
    let expired = grant(&raw, observe, Duration::from_nanos(1))?;
    assert!(run(&expired).is_err());
    let wrong = grant(&raw.replace("request", "REQUEST"), observe, ttl)?;
    assert!(run(&wrong).is_err());
    assert!(wrong.complete("run", learn).is_err());
    assert!(
        import(
            &grant(&raw, observe, ttl)?,
            "run",
            SessionMetadataMode::MigrationFallback
        )
        .is_err()
    );
    for tail in [
        message(json!([{"type":"tool_use"},{"type":"thinking"}])).to_string(),
        message(json!([])).to_string(),
        message(json!([{"type":"tool_use"}])).to_string(),
        message(json!([{"type":"tool_use","id":"c","name":" ","input":{}}])).to_string(),
        message(json!([{"type":"tool_use","id":"c","name":"f","input":1}])).to_string(),
        message(json!([{"type":"tool_use","id":"c","name":"f"}])).to_string(),
        tool("").to_string(),
        tool("a").to_string(),
        r#"{"type":"assistant","message":{"content":[{"type":"tool_use","id":"e","id":"c","name":"f","input":{}}]}}"#.to_owned(),
        json!({"type":"assistant","isMeta":true,"message":{"content":"x"}}).to_string(),
        json!({"type":"assistant","isSidechain":true,"message":{"content":"x"}}).to_string(),
        json!({"type":"assistant","cwd":home.join("other"),"message":{"content":"x"}}).to_string(),
        "{".to_owned(),
        r#"{"type":"assistant","type":"user","message":{"content":"bad"}}"#.to_owned(),
    ] {
        let bad = format!("{raw}{tail}\n");
        std::fs::write(&path, &bad)?;
        let current = grant(&bad, observe, ttl)?;
        assert!(run(&current).is_err());
        assert!(current.complete("run", learn).is_err());
    }
    std::fs::write(&path, &raw)?;
    for change in [0, 1, 2] {
        let mut different = session.clone();
        match change {
            0 => different.cwd = home.join("other"),
            1 => different.title = Some("unselected".into()),
            _ => different.cwd = home.join("unapproved"),
        }
        let cell = grant(&raw, observe, ttl)?;
        let host = ExternalSessionObservationHost::new(cell.clone());
        let ctx = SessionObservationImportContext {
            import_id: "run".into(),
            connection_id: 1,
            request_id: RequestId::Integer(1),
        };
        let other = home.join("different-home");
        let (dir, chosen) = if change == 2 {
            (&other, session.clone())
        } else {
            (&home, different)
        };
        assert!(
            prepare_session_import(dir, chosen, SessionMetadataMode::Embedded, ctx, Some(&host))
                .is_err()
        );
        assert!(cell.complete("run", learn).is_err());
        assert!(run(&cell).is_err());
    }
    let shared = grant(&raw, observe, ttl)?;
    let outcomes = std::thread::scope(|scope| {
        let a = scope.spawn(|| run(&shared).is_ok());
        let b = scope.spawn(|| run(&shared).is_ok());
        usize::from(a.join().unwrap()) + usize::from(b.join().unwrap())
    });
    assert_eq!(outcomes, 1);
    assert_eq!(shared.complete("run", learn)?, 4);
    shared.withdraw();
    println!(
        "{}",
        json!({"rows":4,"tool_share":[[2,3],[2,3],[1,4]],"concurrent_accepts":outcomes,
        "cleared":shared.tool_share(Last::Text).is_err(),"real_users":0,"external_actions":0})
    );
    Ok(())
}
