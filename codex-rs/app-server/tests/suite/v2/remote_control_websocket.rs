use std::io;
use std::io::Cursor;
use std::pin::Pin;
use std::task::Context;
use std::task::Poll;

use anyhow::Result;
use tokio::io::AsyncRead;
use tokio::io::AsyncWrite;
use tokio::io::BufReader;
use tokio::io::ReadBuf;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::accept_async;

/// Replays HTTP bytes consumed by the fixture before the WebSocket handshake.
/// The reader retains any bytes buffered beyond the HTTP request.
pub(super) struct HandshakeStream {
    request: Cursor<Vec<u8>>,
    reader: BufReader<TcpStream>,
}

pub(super) async fn accept_remote_control_websocket(
    listener: &TcpListener,
) -> Result<WebSocketStream<HandshakeStream>> {
    // Model refreshes use the same endpoint and can arrive after enrollment.
    // Keep serving them through the existing HTTP fixture before accepting WS.
    let request = super::read_http_request(listener).await?;
    let stream = HandshakeStream {
        request: Cursor::new(request.wire_bytes),
        reader: request.reader,
    };
    Ok(accept_async(stream).await?)
}

impl AsyncRead for HandshakeStream {
    fn poll_read(
        self: Pin<&mut Self>,
        cx: &mut Context<'_>,
        buf: &mut ReadBuf<'_>,
    ) -> Poll<io::Result<()>> {
        let this = self.get_mut();
        if this.request.position() < this.request.get_ref().len() as u64 {
            return Pin::new(&mut this.request).poll_read(cx, buf);
        }
        Pin::new(&mut this.reader).poll_read(cx, buf)
    }
}

impl AsyncWrite for HandshakeStream {
    fn poll_write(
        self: Pin<&mut Self>,
        cx: &mut Context<'_>,
        buf: &[u8],
    ) -> Poll<io::Result<usize>> {
        Pin::new(self.get_mut().reader.get_mut()).poll_write(cx, buf)
    }

    fn poll_flush(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(self.get_mut().reader.get_mut()).poll_flush(cx)
    }

    fn poll_shutdown(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(self.get_mut().reader.get_mut()).poll_shutdown(cx)
    }
}

#[cfg(test)]
#[path = "remote_control_websocket_tests.rs"]
mod tests;
