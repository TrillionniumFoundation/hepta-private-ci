use codex_client::ByteStream;
use codex_client::StreamError;
use codex_client::sse_stream;
use futures::stream;
use pretty_assertions::assert_eq;
use std::time::Duration;
use tokio::sync::mpsc;

async fn collect_messages(chunks: Vec<Vec<u8>>) -> Vec<String> {
    let stream: ByteStream = Box::pin(stream::iter(
        chunks.into_iter().map(|chunk| Ok(chunk.into())),
    ));
    let (tx, mut rx) = mpsc::channel(/*buffer*/ 4);
    let idle_timeout = Duration::from_secs(/*secs*/ 5);
    sse_stream(stream, idle_timeout, tx);

    let mut messages = Vec::new();
    let terminal = loop {
        match rx.recv().await {
            Some(Ok(message)) => messages.push(message),
            Some(Err(error)) => break error,
            None => panic!("SSE task ended without reporting the stream completion"),
        }
    };
    match terminal {
        StreamError::Stream(message) => {
            assert_eq!(message, "stream closed before completion");
        }
        StreamError::Timeout => panic!("in-memory SSE input unexpectedly timed out"),
    }
    assert!(rx.recv().await.is_none());
    messages
}

#[tokio::test]
async fn sse_stream_accepts_an_initial_utf8_bom() {
    let messages = collect_messages(vec![
        b"\xef\xbb\xbfdata: first\n\n".to_vec(),
        b"data: second\n\n".to_vec(),
    ])
    .await;

    assert_eq!(messages, vec!["first", "second"]);
}

#[tokio::test]
async fn sse_stream_accepts_an_initial_utf8_bom_split_across_chunks() {
    let messages = collect_messages(vec![
        Vec::new(),
        vec![0xef],
        Vec::new(),
        vec![0xbb],
        vec![0xbf],
        b"data: first\n\n".to_vec(),
        b"data: second\n\n".to_vec(),
    ])
    .await;

    assert_eq!(messages, vec!["first", "second"]);
}

#[tokio::test]
async fn sse_stream_keeps_non_initial_utf8_boms() {
    let messages = collect_messages(vec![
        b"data: first\n\n".to_vec(),
        b"\xef\xbb\xbfdata: ignored\n\n".to_vec(),
        "data: \u{feff}second\n\n".as_bytes().to_vec(),
    ])
    .await;

    assert_eq!(messages, vec!["first", "\u{feff}second"]);
}

#[tokio::test]
async fn sse_stream_accepts_a_bom_only_stream() {
    let messages = collect_messages(vec![Vec::new(), b"\xef\xbb\xbf".to_vec(), Vec::new()]).await;

    assert_eq!(messages, Vec::<String>::new());
}
