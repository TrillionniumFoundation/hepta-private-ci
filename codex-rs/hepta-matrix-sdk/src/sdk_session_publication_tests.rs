use super::*;
use pretty_assertions::assert_eq;

#[test]
fn session_publication_round_trips_created_and_replaced_tokens()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    #[cfg(not(windows))]
    let destination = temporary.path().join("session.json");
    #[cfg(windows)]
    let destination = std::sync::Arc::new(
        crate::sdk_session_windows::RetainedSessionStore::prepare(
            &temporary.path().join("owner"),
        )?,
    );
    assert!(load_session(&destination)?.is_none());

    for (access, refresh) in [
        ("first-access", "first-refresh"),
        ("replacement-access", "replacement-refresh"),
    ] {
        let session = MatrixSession {
            meta: crate::SessionMeta {
                user_id: "@session:example.test".try_into()?,
                device_id: "publication-test".into(),
            },
            tokens: crate::SessionTokens {
                access_token: access.to_owned(),
                refresh_token: Some(refresh.to_owned()),
            },
        };
        persist_session(&destination, &session)?;
        assert_eq!(
            serde_json::to_value(load_session(&destination)?)?,
            serde_json::to_value(Some(&session))?
        );
        #[cfg(not(windows))]
        let entries = std::fs::read_dir(temporary.path())?
            .map(|entry| entry.map(|entry| entry.file_name()))
            .collect::<Result<Vec<_>, _>>()?;
        #[cfg(not(windows))]
        assert_eq!(entries, vec![std::ffi::OsString::from("session.json")]);
        #[cfg(windows)]
        {
            let mut entries = std::fs::read_dir(temporary.path().join("owner"))?
                .map(|entry| entry.map(|entry| entry.file_name()))
                .collect::<Result<Vec<_>, _>>()?;
            entries.sort();
            assert_eq!(
                entries,
                [".session.lock", "cache", "session.json", "state"]
                    .map(std::ffi::OsString::from)
                    .to_vec(),
            );
        }
    }
    Ok(())
}
