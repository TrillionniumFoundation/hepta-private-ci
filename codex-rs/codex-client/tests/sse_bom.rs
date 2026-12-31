use codex_client::ByteStream;
use codex_client::sse_stream;
use futures::StreamExt;
use futures::stream;
use std::error::Error;
use std::io;
use tokio::sync::mpsc;
use tokio::time::Duration;
use tokio::time::timeout;

#[tokio::test]
async fn sse_accepts_a_leading_bom_at_every_byte_boundary() -> Result<(), Box<dyn Error>> {
    let input = "\u{feff}data: first\n\ndata: \u{feff}second\n\n".as_bytes();
    for split in 0..=input.len() {
        let chunks = [input[..split].to_vec(), input[split..].to_vec()];
        let bytes: ByteStream =
            stream::iter(chunks.into_iter().map(|chunk| Ok(chunk.into()))).boxed();
        let (tx, mut rx) = mpsc::channel(/*buffer*/ 4);
        sse_stream(bytes, Duration::from_secs(/*secs*/ 2), tx);

        let mut events = Vec::new();
        for _ in 0..2 {
            let event = timeout(Duration::from_secs(/*secs*/ 2), rx.recv())
                .await?
                .ok_or_else(|| {
                    io::Error::new(
                        io::ErrorKind::UnexpectedEof,
                        "SSE reader exited before delivering both frames",
                    )
                })??;
            events.push(event);
        }
        assert_eq!(events, ["first", "\u{feff}second"], "split at byte {split}");
    }
    Ok(())
}
