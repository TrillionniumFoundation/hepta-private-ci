use std::future::Future;
use std::io;
use std::pin::Pin;
use std::task::Context;
use std::task::Poll;
use std::time::Duration;

use anyhow::Result;
use pretty_assertions::assert_eq;
use tokio::io::AsyncRead;
use tokio::io::AsyncWriteExt;
use tokio::io::ReadBuf;
use tokio::sync::oneshot;
use tokio::time::timeout;

use super::FRAGMENT_BYTES;
use super::StderrFragment;
use super::StdioStderrReader;

async fn collect<R: AsyncRead + Unpin>(
    reader: &mut StdioStderrReader<R>,
) -> io::Result<Vec<StderrFragment>> {
    let mut fragments = Vec::new();
    while let Some(fragment) = reader.next_fragment().await? {
        assert!(fragment.text.len() <= FRAGMENT_BYTES);
        fragments.push(fragment);
    }
    Ok(fragments)
}

#[tokio::test]
async fn preserves_short_lines_crlf_blank_lines_and_unterminated_eof() -> Result<()> {
    let mut reader = StdioStderrReader::new(&b"alpha\n\nbeta\r\nlast\r"[..]);
    assert_eq!(
        collect(&mut reader).await?,
        vec![
            StderrFragment {
                text: "alpha".to_string(),
                line_complete: true,
            },
            StderrFragment {
                text: String::new(),
                line_complete: true,
            },
            StderrFragment {
                text: "beta".to_string(),
                line_complete: true,
            },
            StderrFragment {
                text: "last\r".to_string(),
                line_complete: true,
            },
        ]
    );
    assert_eq!(reader.next_fragment().await?, None);
    Ok(())
}

#[tokio::test]
async fn exact_buffer_line_and_crlf_do_not_create_empty_fragments() -> Result<()> {
    let exact = "x".repeat(FRAGMENT_BYTES);
    let longer = "y".repeat(FRAGMENT_BYTES + 1);
    let input = format!("{exact}\r\n\n{longer}\n");
    let mut reader = StdioStderrReader::new(input.as_bytes());
    assert_eq!(
        collect(&mut reader).await?,
        vec![
            StderrFragment {
                text: exact,
                line_complete: true,
            },
            StderrFragment {
                text: String::new(),
                line_complete: true,
            },
            StderrFragment {
                text: "y".repeat(FRAGMENT_BYTES),
                line_complete: false,
            },
            StderrFragment {
                text: "y".to_string(),
                line_complete: true,
            },
        ]
    );
    Ok(())
}

#[tokio::test]
async fn duplex_reads_preserve_utf8_across_fragment_and_read_boundaries() -> Result<()> {
    let prefix = "a".repeat(FRAGMENT_BYTES - 1);
    let input = format!("{prefix}€β\n");
    let (stream, mut writer) = tokio::io::duplex(/*max_buf_size*/ 7);
    let write_task = tokio::spawn(async move { writer.write_all(input.as_bytes()).await });
    let mut reader = StdioStderrReader::new(stream);
    assert_eq!(
        timeout(Duration::from_secs(/*secs*/ 5), collect(&mut reader)).await??,
        vec![
            StderrFragment {
                text: prefix,
                line_complete: false,
            },
            StderrFragment {
                text: "€β".to_string(),
                line_complete: true,
            },
        ]
    );
    write_task.await??;
    Ok(())
}

#[tokio::test]
async fn long_line_yields_before_lf_or_eof_and_survives_cancelled_next() -> Result<()> {
    let (stream, mut writer) = tokio::io::duplex(/*max_buf_size*/ 64);
    let (written_tx, written_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let write_task = tokio::spawn(async move {
        writer.write_all(&vec![b'x'; 2 * FRAGMENT_BYTES + 3]).await?;
        let _ = written_tx.send(());
        release_rx.await?;
        writer.write_all(b"\ntail\n").await?;
        Ok::<(), anyhow::Error>(())
    });
    let mut reader = StdioStderrReader::new(stream);
    for _ in 0..2 {
        assert_eq!(
            timeout(Duration::from_secs(/*secs*/ 5), reader.next_fragment()).await??,
            Some(StderrFragment {
                text: "x".repeat(FRAGMENT_BYTES),
                line_complete: false,
            })
        );
    }
    timeout(Duration::from_secs(/*secs*/ 5), written_rx).await??;
    // The real writer still holds the stream open and cannot send LF until released.
    // Do not infer an exact underlying poll_read suspension point from this one poll.
    let mut pending = Box::pin(reader.next_fragment());
    std::future::poll_fn(|cx| {
        assert!(pending.as_mut().poll(cx).is_pending());
        Poll::Ready(())
    })
    .await;
    drop(pending);
    release_tx.send(()).expect("writer is still waiting");
    assert_eq!(
        timeout(Duration::from_secs(/*secs*/ 5), collect(&mut reader)).await??,
        vec![
            StderrFragment {
                text: "xxx".to_string(),
                line_complete: true,
            },
            StderrFragment {
                text: "tail".to_string(),
                line_complete: true,
            },
        ]
    );
    write_task.await??;
    Ok(())
}

#[tokio::test]
async fn invalid_utf8_and_incomplete_eof_remain_read_errors() -> Result<()> {
    for input in [b"\xff\n".as_slice(), b"\xe2\x82".as_slice()] {
        let mut reader = StdioStderrReader::new(input);
        let error = reader.next_fragment().await.expect_err("invalid UTF-8");
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
        assert_eq!(error.to_string(), "stream did not contain valid UTF-8");
    }
    let mut reader = StdioStderrReader::new(&b"ok\n\xff\n"[..]);
    assert_eq!(
        reader.next_fragment().await?,
        Some(StderrFragment {
            text: "ok".to_string(),
            line_complete: true,
        })
    );
    assert_eq!(
        reader.next_fragment().await.unwrap_err().kind(),
        io::ErrorKind::InvalidData
    );
    Ok(())
}

struct FailingRead {
    bytes: Vec<u8>,
    position: usize,
    eof_once: bool,
}

impl AsyncRead for FailingRead {
    fn poll_read(
        mut self: Pin<&mut Self>,
        _cx: &mut Context<'_>,
        output: &mut ReadBuf<'_>,
    ) -> Poll<io::Result<()>> {
        if self.position == self.bytes.len() {
            if self.eof_once {
                self.eof_once = false;
                return Poll::Ready(Ok(()));
            }
            return Poll::Ready(Err(io::Error::new(
                io::ErrorKind::BrokenPipe,
                "stderr fixture read failure",
            )));
        }
        let count = output.remaining().min(self.bytes.len() - self.position);
        output.put_slice(&self.bytes[self.position..self.position + count]);
        self.position += count;
        Poll::Ready(Ok(()))
    }
}

#[tokio::test]
async fn io_error_is_returned_after_an_already_emitted_long_line_prefix() -> Result<()> {
    let mut reader = StdioStderrReader::new(FailingRead {
        bytes: vec![b'p'; FRAGMENT_BYTES + 2],
        position: 0,
        eof_once: false,
    });
    assert_eq!(
        reader.next_fragment().await?,
        Some(StderrFragment {
            text: "p".repeat(FRAGMENT_BYTES),
            line_complete: false,
        })
    );
    let error = reader.next_fragment().await.unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::BrokenPipe);
    assert_eq!(error.to_string(), "stderr fixture read failure");
    Ok(())
}

#[tokio::test]
async fn eof_after_one_extra_byte_is_drained_without_reading_again() -> Result<()> {
    // This test AsyncRead returns EOF once, then errors if it is polled again.
    // This makes a repeated-read bug observable without relying on a timeout.
    let mut reader = StdioStderrReader::new(FailingRead {
        bytes: vec![b'z'; FRAGMENT_BYTES + 1],
        position: 0,
        eof_once: true,
    });
    assert_eq!(
        collect(&mut reader).await?,
        vec![
            StderrFragment {
                text: "z".repeat(FRAGMENT_BYTES),
                line_complete: false,
            },
            StderrFragment {
                text: "z".to_string(),
                line_complete: true,
            },
        ]
    );
    assert_eq!(reader.next_fragment().await?, None);
    Ok(())
}

#[cfg(unix)]
#[test]
fn real_stdio_client_logs_fragments_before_child_lf_or_eof() -> Result<()> {
    use std::collections::HashMap;

    use tracing::field::Field;
    use tracing::field::Visit;
    use tracing_subscriber::Layer;
    use tracing_subscriber::layer::Context as LayerContext;
    use tracing_subscriber::layer::SubscriberExt;

    use super::super::ExecServerClient;
    use crate::client_api::StdioExecServerCommand;
    use crate::client_api::StdioExecServerConnectArgs;

    #[derive(Default)]
    struct LogFields {
        message: String,
        line_complete: Option<bool>,
    }
    impl Visit for LogFields {
        fn record_debug(&mut self, field: &Field, value: &dyn std::fmt::Debug) {
            if field.name() == "message" {
                self.message = format!("{value:?}");
            }
        }
        fn record_bool(&mut self, field: &Field, value: bool) {
            if field.name() == "line_complete" {
                self.line_complete = Some(value);
            }
        }
    }
    struct Capture(tokio::sync::mpsc::Sender<StderrFragment>);
    impl Layer<tracing_subscriber::Registry> for Capture {
        fn on_event(
            &self,
            event: &tracing::Event<'_>,
            _context: LayerContext<'_, tracing_subscriber::Registry>,
        ) {
            let mut fields = LogFields::default();
            event.record(&mut fields);
            if let Some(line_complete) = fields.line_complete
                && let Some(text) = fields.message.strip_prefix("exec-server stdio stderr: ")
            {
                assert!(!matches!(
                    self.0.try_send(StderrFragment {
                        text: text.to_string(),
                        line_complete,
                    }),
                    Err(tokio::sync::mpsc::error::TrySendError::Full(_))
                ));
            }
        }
    }
    let (tx, mut rx) = tokio::sync::mpsc::channel(/*buffer*/ 8);
    let subscriber = tracing_subscriber::registry().with(Capture(tx));
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    // The subscriber covers this current-thread runtime, including the real detached reader.
    // No global subscriber or test-only production hook is installed.
    tracing::subscriber::with_default(subscriber, || {
        runtime.block_on(async {
            timeout(Duration::from_secs(/*secs*/ 5), async {
                let body = "x".repeat(2 * FRAGMENT_BYTES + 3);
                let script = format!(
                    "IFS= read -r _initialize; printf '%s\\n' '{{\"id\":1,\"result\":{{\"sessionId\":\"stderr-test\"}}}}'; IFS= read -r _initialized; printf '%s' '{body}' >&2; IFS= read -r _keepalive"
                );
                let client = ExecServerClient::connect_stdio_command(StdioExecServerConnectArgs {
                    command: StdioExecServerCommand {
                        program: "sh".to_string(),
                        args: vec!["-c".to_string(), script],
                        env: HashMap::new(),
                        cwd: None,
                    },
                    client_name: "stderr-test-client".to_string(),
                    initialize_timeout: Duration::from_secs(/*secs*/ 5),
                    resume_session_id: None,
                })
                .await?;
                assert_eq!(client.session_id().as_deref(), Some("stderr-test"));
                for _ in 0..2 {
                    assert_eq!(
                        rx.recv().await,
                        Some(StderrFragment {
                            text: "x".repeat(FRAGMENT_BYTES),
                            line_complete: false,
                        })
                    );
                }
                // The peer has neither emitted LF on stderr nor closed it. Normal client
                // ownership still handles the child when this handle is dropped.
                drop(client);
                Ok::<(), anyhow::Error>(())
            })
            .await?
        })
    })
}
