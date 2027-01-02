use std::collections::VecDeque;
use std::future::ready;
use std::io;

use pretty_assertions::assert_eq;

use super::DirectoryApp;
use super::DirectoryListResponse;
use super::list_directory_connectors;

fn page(id: &str, next_token: Option<&str>) -> DirectoryListResponse {
    DirectoryListResponse {
        apps: vec![DirectoryApp {
            id: id.to_string(),
            name: id.to_string(),
            description: None,
            logo_url: None,
            logo_url_dark: None,
            icon_assets: None,
            icon_dark_assets: None,
            distribution_channel: None,
            branding: None,
            app_metadata: None,
            labels: None,
            visibility: None,
        }],
        next_token: next_token.map(str::to_string),
    }
}

#[tokio::test]
async fn repeated_cursor_stops_before_a_third_fetch() {
    let mut pages = VecDeque::from([page("first", Some(" t ")), page("second", Some("t"))]);
    let mut paths = Vec::new();
    let error = list_directory_connectors(&mut |path| {
        paths.push(path);
        ready(
            pages
                .pop_front()
                .ok_or_else(|| anyhow::anyhow!("unexpected fetch after repeated cursor")),
        )
    })
    .await
    .expect_err("repeated cursor must terminate pagination");

    assert_eq!(
        (error.to_string(), paths),
        (
            "connector directory returned a repeated pagination token".to_string(),
            vec![
                "/connectors/directory/list?external_logos=true".to_string(),
                "/connectors/directory/list?token=t&external_logos=true".to_string(),
            ],
        )
    );
}

#[tokio::test]
async fn a_multi_cursor_cycle_stops_before_requesting_an_old_cursor() {
    let mut pages = VecDeque::from([
        page("first", Some("a")),
        page("second", Some("b")),
        page("third", Some("a")),
    ]);
    let mut paths = Vec::new();
    let error = list_directory_connectors(&mut |path| {
        paths.push(path);
        ready(
            pages
                .pop_front()
                .ok_or_else(|| anyhow::anyhow!("unexpected fetch after cursor cycle")),
        )
    })
    .await
    .expect_err("cursor cycle must terminate pagination");

    assert_eq!(
        (error.to_string(), paths),
        (
            "connector directory returned a repeated pagination token".to_string(),
            vec![
                "/connectors/directory/list?external_logos=true".to_string(),
                "/connectors/directory/list?token=a&external_logos=true".to_string(),
                "/connectors/directory/list?token=b&external_logos=true".to_string(),
            ],
        )
    );
}

#[tokio::test]
async fn distinct_cursors_keep_page_order_encoding_and_empty_token_termination()
-> anyhow::Result<()> {
    let mut first = page("first", Some(" page 2 "));
    let mut hidden = first.apps[0].clone();
    hidden.id = "hidden".to_string();
    hidden.visibility = Some("HIDDEN".to_string());
    first.apps.push(hidden);
    let mut pages = VecDeque::from([
        first,
        page("second", Some("page/3")),
        page("third", Some(" \t ")),
    ]);
    let mut paths = Vec::new();
    let apps = list_directory_connectors(&mut |path| {
        paths.push(path);
        ready(
            pages
                .pop_front()
                .ok_or_else(|| anyhow::anyhow!("unexpected fetch after empty cursor")),
        )
    })
    .await?;

    assert_eq!(
        (
            apps.into_iter().map(|app| app.id).collect::<Vec<_>>(),
            paths,
        ),
        (
            vec!["first".to_string(), "second".to_string(), "third".to_string()],
            vec![
                "/connectors/directory/list?external_logos=true".to_string(),
                "/connectors/directory/list?token=page%202&external_logos=true".to_string(),
                "/connectors/directory/list?token=page%2F3&external_logos=true".to_string(),
            ],
        )
    );
    Ok(())
}

#[tokio::test]
async fn a_page_error_keeps_its_original_typed_cause() {
    let mut pages = VecDeque::from([
        Ok(page("first", Some("next"))),
        Err(anyhow::Error::new(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "page denied",
        ))),
    ]);
    let mut paths = Vec::new();
    let error = list_directory_connectors(&mut |path| {
        paths.push(path);
        ready(
            pages
                .pop_front()
                .unwrap_or_else(|| Err(anyhow::anyhow!("unexpected fetch after page error"))),
        )
    })
    .await
    .expect_err("original page error must be returned");
    let source = error
        .downcast_ref::<io::Error>()
        .expect("typed page error must be preserved");

    assert_eq!(
        (source.kind(), source.to_string(), paths),
        (
            io::ErrorKind::PermissionDenied,
            "page denied".to_string(),
            vec![
                "/connectors/directory/list?external_logos=true".to_string(),
                "/connectors/directory/list?token=next&external_logos=true".to_string(),
            ],
        )
    );
}
