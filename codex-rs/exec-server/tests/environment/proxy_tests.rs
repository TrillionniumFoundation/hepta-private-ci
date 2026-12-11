use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use anyhow::Context;
use futures::SinkExt;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use tokio::io::AsyncRead;
use tokio::io::AsyncWrite;
use tokio::io::AsyncWriteExt;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio::task::JoinError;
use tokio::time::timeout;
use tokio_tungstenite::MaybeTlsStream;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::connect_async;
use tokio_tungstenite::tungstenite::Error as WebSocketError;
use tokio_tungstenite::tungstenite::Message;
use tokio_tungstenite::tungstenite::error::ProtocolError;
use tokio_util::task::AbortOnDropHandle;

use super::run_capability_discovery_proxy;

type Downstream = WebSocketStream<MaybeTlsStream<TcpStream>>;
type Upstream = WebSocketStream<TcpStream>;

struct ProxyFixture {
    upstream_listener: TcpListener,
    proxy_url: String,
    discovery_attempts: Arc<AtomicUsize>,
    proxy_task: AbortOnDropHandle<anyhow::Result<()>>,
}

impl ProxyFixture {
    async fn start() -> anyhow::Result<Self> {
        let upstream_listener = TcpListener::bind("127.0.0.1:0").await?;
        let upstream_url = format!("ws://{}", upstream_listener.local_addr()?);
        let proxy_listener = TcpListener::bind("127.0.0.1:0").await?;
        let proxy_url = format!("ws://{}", proxy_listener.local_addr()?);
        let discovery_attempts = Arc::new(AtomicUsize::new(0));
        let proxy_task = AbortOnDropHandle::new(tokio::spawn(run_capability_discovery_proxy(
            proxy_listener,
            upstream_url,
            Arc::clone(&discovery_attempts),
        )));
        Ok(Self {
            upstream_listener,
            proxy_url,
            discovery_attempts,
            proxy_task,
        })
    }
}

async fn connect_pair(
    proxy_url: &str,
    upstream_listener: &TcpListener,
) -> anyhow::Result<(Downstream, Upstream)> {
    tokio::try_join!(
        async {
            let (downstream, _) = connect_async(proxy_url)
                .await
                .context("connect the downstream test peer")?;
            Ok::<_, anyhow::Error>(downstream)
        },
        async {
            let (stream, _) = upstream_listener
                .accept()
                .await
                .context("accept the upstream test peer")?;
            accept_async(stream)
                .await
                .context("complete the upstream test handshake")
        }
    )
}

async fn echo_through_proxy(
    downstream: &mut Downstream,
    upstream: &mut Upstream,
    text: &str,
) -> anyhow::Result<()> {
    let expected = Message::Text(text.into());
    downstream.send(expected.clone()).await?;
    let received = upstream
        .next()
        .await
        .transpose()?
        .context("proxy ended before forwarding the request")?;
    assert_eq!(expected, received);
    upstream.send(received).await?;
    let received = downstream
        .next()
        .await
        .transpose()?
        .context("proxy ended before forwarding the response")?;
    assert_eq!(expected, received);
    Ok(())
}

async fn observe_unclosed_connection<S>(stream: &mut WebSocketStream<S>) -> anyhow::Result<()>
where
    S: AsyncRead + AsyncWrite + Unpin,
{
    match stream.next().await {
        Some(Err(WebSocketError::Protocol(ProtocolError::ResetWithoutClosingHandshake))) => Ok(()),
        other => anyhow::bail!(
            "expected the completed connection's unclosed-handshake EOF, got {other:?}"
        ),
    }
}

fn unexpected_proxy_exit(result: Result<anyhow::Result<()>, JoinError>) -> anyhow::Result<()> {
    let result = result.context("join the capability proxy listener")?;
    match result {
        Ok(()) => anyhow::bail!("proxy listener stopped before the replacement exchange"),
        Err(error) => {
            if let Some(error) = error.downcast_ref::<WebSocketError>() {
                eprintln!("proxy_error_variant={error:?}");
            }
            Err(error).context("proxy listener failed during connection turnover")
        }
    }
}

enum DisconnectedEndpoint {
    Downstream,
    Upstream,
}

async fn continuation_after_eof(endpoint: DisconnectedEndpoint) -> anyhow::Result<()> {
    let ProxyFixture {
        upstream_listener,
        proxy_url,
        discovery_attempts,
        mut proxy_task,
    } = ProxyFixture::start().await?;
    let (mut downstream, mut upstream) = connect_pair(&proxy_url, &upstream_listener).await?;
    // This complete exchange proves both proxy handshakes have returned and
    // the forwarding loop is active before either endpoint is dropped.
    echo_through_proxy(
        &mut downstream,
        &mut upstream,
        r#"{"method":"proxy_test_echo","params":{"phase":"barrier"}}"#,
    )
    .await?;
    match endpoint {
        DisconnectedEndpoint::Downstream => {
            drop(downstream);
            observe_unclosed_connection(&mut upstream).await?;
            drop(upstream);
        }
        DisconnectedEndpoint::Upstream => {
            drop(upstream);
            observe_unclosed_connection(&mut downstream).await?;
            drop(downstream);
        }
    }

    let replacement = async {
        let (mut downstream, mut upstream) = connect_pair(&proxy_url, &upstream_listener).await?;
        echo_through_proxy(
            &mut downstream,
            &mut upstream,
            r#"{"method":"proxy_test_echo","params":{"phase":"replacement"}}"#,
        )
        .await?;
        Ok::<_, anyhow::Error>(())
    };
    let replacement_result = tokio::select! {
        result = &mut proxy_task => return unexpected_proxy_exit(result),
        result = replacement => result,
    };
    if let Err(error) = replacement_result {
        // The original listener can finish just as the replacement connect
        // fails. Read its actual error, within the same outer test deadline.
        return unexpected_proxy_exit((&mut proxy_task).await)
            .with_context(|| format!("replacement exchange failed: {error:#}"));
    }
    if proxy_task.is_finished() {
        return unexpected_proxy_exit((&mut proxy_task).await);
    }
    assert_eq!(0, discovery_attempts.load(Ordering::SeqCst));
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn downstream_eof_preserves_listener_for_next_connection() -> anyhow::Result<()> {
    timeout(
        Duration::from_secs(12),
        continuation_after_eof(DisconnectedEndpoint::Downstream),
    )
    .await
    .context("downstream EOF continuation component timed out")?
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn upstream_eof_preserves_listener_for_next_connection() -> anyhow::Result<()> {
    timeout(
        Duration::from_secs(12),
        continuation_after_eof(DisconnectedEndpoint::Upstream),
    )
    .await
    .context("upstream EOF continuation component timed out")?
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn malformed_json_remains_fatal() -> anyhow::Result<()> {
    timeout(Duration::from_secs(12), async {
        let ProxyFixture {
            upstream_listener,
            proxy_url,
            discovery_attempts,
            proxy_task,
        } = ProxyFixture::start().await?;
        let (mut downstream, mut upstream) = connect_pair(&proxy_url, &upstream_listener).await?;
        echo_through_proxy(
            &mut downstream,
            &mut upstream,
            r#"{"method":"proxy_test_echo","params":{"phase":"barrier"}}"#,
        )
        .await?;
        downstream.send(Message::Text("{".into())).await?;
        let error = match proxy_task.await.context("join the malformed JSON proxy")? {
            Err(error) => error,
            Ok(()) => anyhow::bail!("malformed JSON must fail the proxy listener"),
        };
        assert!(
            error.downcast_ref::<serde_json::Error>().is_some(),
            "{error:#}"
        );
        assert_eq!(0, discovery_attempts.load(Ordering::SeqCst));
        Ok::<_, anyhow::Error>(())
    })
    .await
    .context("malformed JSON component timed out")?
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn invalid_opcode_remains_fatal() -> anyhow::Result<()> {
    timeout(Duration::from_secs(12), async {
        let ProxyFixture {
            upstream_listener,
            proxy_url,
            discovery_attempts,
            proxy_task,
        } = ProxyFixture::start().await?;
        let (mut downstream, mut upstream) = connect_pair(&proxy_url, &upstream_listener).await?;
        echo_through_proxy(
            &mut downstream,
            &mut upstream,
            r#"{"method":"proxy_test_echo","params":{"phase":"barrier"}}"#,
        )
        .await?;
        // FIN plus reserved opcode 3, mask flag, zero payload, zero mask.
        downstream
            .get_mut()
            .write_all(&[0x83, 0x80, 0, 0, 0, 0])
            .await?;
        let error = match proxy_task.await.context("join the invalid opcode proxy")? {
            Err(error) => error,
            Ok(()) => anyhow::bail!("invalid opcode must fail the proxy listener"),
        };
        assert!(
            matches!(
                error.downcast_ref::<WebSocketError>(),
                Some(WebSocketError::Protocol(ProtocolError::InvalidOpcode(3)))
            ),
            "{error:#}"
        );
        assert_eq!(0, discovery_attempts.load(Ordering::SeqCst));
        Ok::<_, anyhow::Error>(())
    })
    .await
    .context("invalid opcode component timed out")?
}
