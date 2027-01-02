use std::io::Cursor;
use std::io::ErrorKind;

use anyhow::Context;
use anyhow::Result;
use futures::SinkExt;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio::time::timeout;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::connect_async;
use tokio_tungstenite::tungstenite::Error;
use tokio_tungstenite::tungstenite::Message;
use tokio_tungstenite::tungstenite::error::ProtocolError;

use super::super::DEFAULT_TIMEOUT;
use super::super::read_enroll_request;
use super::super::read_http_request;
use super::super::respond_with_json;
use super::HandshakeStream;
use super::accept_remote_control_websocket;

#[tokio::test]
async fn models_refresh_after_enrollment_precedes_valid_websocket() -> Result<()> {
    timeout(DEFAULT_TIMEOUT, async {
        let listener = TcpListener::bind("127.0.0.1:0").await?;
        let address = listener.local_addr()?;
        let server = async {
            let (request_line, reader) = read_enroll_request(&listener).await?;
            assert_eq!(request_line, "POST /backend-api/enroll HTTP/1.1");
            respond_with_json(reader.into_inner(), serde_json::json!({ "enrolled": true })).await?;
            let mut websocket = accept_remote_control_websocket(&listener).await?;
            assert_eq!(
                websocket.next().await.context("missing client frame")??,
                Message::Text("client frame".into())
            );
            websocket.send(Message::Text("server frame".into())).await?;
            Ok::<_, anyhow::Error>(())
        };
        let client = async {
            let mut enroll = TcpStream::connect(address).await?;
            enroll
                .write_all(b"POST /backend-api/enroll HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n")
                .await?;
            let mut enrolled = String::new();
            enroll.read_to_string(&mut enrolled).await?;
            assert!(enrolled.starts_with("HTTP/1.1 200 OK\r\n"));
            assert_eq!(
                enrolled
                    .split_once("\r\n\r\n")
                    .context("missing enrollment body")?
                    .1,
                "{\"enrolled\":true}"
            );

            let mut refresh = TcpStream::connect(address).await?;
            refresh
                .write_all(b"GET /backend-api//v1/models?client_version=0.0.0 HTTP/1.1\r\nHost: localhost\r\n\r\n")
                .await?;
            let mut models = String::new();
            refresh.read_to_string(&mut models).await?;
            assert!(models.starts_with("HTTP/1.1 200 OK\r\n"));
            assert_eq!(
                models
                    .split_once("\r\n\r\n")
                    .context("missing models body")?
                    .1,
                "{\"models\":[]}"
            );

            let (mut websocket, response) =
                connect_async(format!("ws://{address}/backend-api/remote-control")).await?;
            assert_eq!(response.status(), http::StatusCode::SWITCHING_PROTOCOLS);
            websocket.send(Message::Text("client frame".into())).await?;
            assert_eq!(
                websocket.next().await.context("missing server frame")??,
                Message::Text("server frame".into())
            );
            Ok::<_, anyhow::Error>(())
        };
        tokio::try_join!(server, client)?;
        Ok::<_, anyhow::Error>(())
    })
    .await?
}

#[tokio::test]
async fn websocket_upgrade_preserves_a_buffered_client_frame() -> Result<()> {
    timeout(DEFAULT_TIMEOUT, async {
        let listener = TcpListener::bind("127.0.0.1:0").await?;
        let address = listener.local_addr()?;
        let server = async {
            let mut request = read_http_request(&listener).await?;
            assert!(!request.reader.fill_buf().await?.is_empty());
            let mut websocket = accept_async(HandshakeStream {
                request: Cursor::new(request.wire_bytes),
                reader: request.reader,
            })
            .await?;
            assert_eq!(
                websocket
                    .next()
                    .await
                    .context("missing buffered client frame")??,
                Message::Text("ok".into())
            );
            Ok::<_, anyhow::Error>(())
        };
        let client = async {
            let mut stream = TcpStream::connect(address).await?;
            let mut request = b"GET /backend-api/remote-control HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n".to_vec();
            // A masked final text frame travels in the same write as the handshake.
            request.extend_from_slice(&[
                0x81,
                0x82,
                0x11,
                0x22,
                0x33,
                0x44,
                b'o' ^ 0x11,
                b'k' ^ 0x22,
            ]);
            stream.write_all(&request).await?;
            let mut response = String::new();
            stream.read_to_string(&mut response).await?;
            assert!(response.starts_with("HTTP/1.1 101 Switching Protocols\r\n"));
            Ok::<_, anyhow::Error>(())
        };
        tokio::try_join!(server, client)?;
        Ok::<_, anyhow::Error>(())
    })
    .await?
}

#[tokio::test]
async fn ordinary_http_request_is_not_accepted_as_websocket() -> Result<()> {
    timeout(DEFAULT_TIMEOUT, async {
        let listener = TcpListener::bind("127.0.0.1:0").await?;
        let address = listener.local_addr()?;
        let server = async {
            let error = match accept_remote_control_websocket(&listener).await {
                Ok(_) => anyhow::bail!("ordinary HTTP request unexpectedly became a WebSocket"),
                Err(error) => error,
            };
            assert!(matches!(
                error.downcast_ref::<Error>(),
                Some(Error::Protocol(
                    ProtocolError::MissingConnectionUpgradeHeader
                ))
            ));
            Ok::<_, anyhow::Error>(())
        };
        let client = async {
            let mut stream = TcpStream::connect(address).await?;
            stream
                .write_all(b"GET /backend-api/remote-control HTTP/1.1\r\nHost: localhost\r\n\r\n")
                .await?;
            let mut response = Vec::new();
            stream.read_to_end(&mut response).await?;
            Ok::<_, anyhow::Error>(())
        };
        tokio::try_join!(server, client)?;
        Ok::<_, anyhow::Error>(())
    })
    .await?
}

#[tokio::test]
async fn closed_request_line_and_partial_headers_return_unexpected_eof() -> Result<()> {
    let requests: [&[u8]; 2] = [
        b"",
        b"GET /backend-api/remote-control HTTP/1.1\r\nHost: localhost\r\n",
    ];
    for request in requests {
        timeout(DEFAULT_TIMEOUT, async {
            let listener = TcpListener::bind("127.0.0.1:0").await?;
            let address = listener.local_addr()?;
            let server = async {
                let error = match accept_remote_control_websocket(&listener).await {
                    Ok(_) => {
                        anyhow::bail!("incomplete HTTP request unexpectedly became a WebSocket")
                    }
                    Err(error) => error,
                };
                assert_eq!(
                    error
                        .downcast_ref::<std::io::Error>()
                        .map(std::io::Error::kind),
                    Some(ErrorKind::UnexpectedEof)
                );
                Ok::<_, anyhow::Error>(())
            };
            let client = async {
                let mut stream = TcpStream::connect(address).await?;
                stream.write_all(request).await?;
                stream.shutdown().await?;
                let mut response = Vec::new();
                stream.read_to_end(&mut response).await?;
                Ok::<_, anyhow::Error>(())
            };
            tokio::try_join!(server, client)?;
            Ok::<_, anyhow::Error>(())
        })
        .await??;
    }
    Ok(())
}
