use std::io::Read;
use std::io::Write;
use std::net::TcpListener;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

use pretty_assertions::assert_eq;

use super::ClientRouteClass;
use super::HttpClientBuilder;
use super::HttpClientFactory;
use super::HttpProviderEffectAdapter;
use super::OutboundProxyPolicy;
use super::ProviderEffectAdapter;
use super::ProviderEffectDispatch;
use super::ProviderEffectLookup;

// The peer deliberately withholds EOF after its response prefix. A size limit
// must reject an oversized response without waiting for the rest of the peer's
// stream; checking only after collecting the complete body cannot do that.
struct HeldResponse {
    url: String,
    release: mpsc::Sender<()>,
    worker: Option<thread::JoinHandle<()>>,
}

impl HeldResponse {
    fn start(prefix: Vec<u8>) -> Self {
        let listener = TcpListener::bind("127.0.0.1:0").expect("response listener");
        listener
            .set_nonblocking(true)
            .expect("nonblocking listener");
        let url = format!(
            "http://{}/response",
            listener.local_addr().expect("address")
        );
        let (release, released) = mpsc::channel();
        let worker = thread::spawn(move || {
            let mut stream = loop {
                match listener.accept() {
                    Ok((stream, _)) => break stream,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        match released.recv_timeout(Duration::from_millis(5)) {
                            Err(mpsc::RecvTimeoutError::Timeout) => {}
                            _ => return,
                        }
                    }
                    Err(error) => panic!("accept response request: {error}"),
                }
            };
            // Accepted socket blocking behavior differs by platform.
            stream
                .set_nonblocking(false)
                .expect("blocking response stream");
            stream
                .set_read_timeout(Some(Duration::from_secs(5)))
                .expect("request timeout");
            stream
                .set_write_timeout(Some(Duration::from_secs(5)))
                .expect("response timeout");
            let mut request = Vec::new();
            while !request.ends_with(b"\r\n\r\n") {
                assert!(request.len() < 16_384, "fixture request header bound");
                let mut byte = [0_u8; 1];
                stream.read_exact(&mut byte).expect("request header");
                request.extend_from_slice(&byte);
            }
            stream.write_all(&prefix).expect("response prefix");
            stream.flush().expect("response flush");
            // Drop releases a completed check immediately. This fallback also
            // bounds cleanup if a client fails before receiving the headers.
            let _ = released.recv_timeout(Duration::from_secs(15));
        });
        Self {
            url,
            release,
            worker: Some(worker),
        }
    }

    async fn response(&self) -> codex_http_client::HttpResponse {
        let factory = HttpClientFactory::new(OutboundProxyPolicy::ReqwestDefault);
        let client = HttpClientBuilder::new()
            .without_redirects()
            .without_request_logging()
            .build_respecting_outbound_proxy_policy(&factory, &self.url, ClientRouteClass::Api)
            .expect("fixture client");
        client
            .get(&self.url)
            .timeout(Duration::from_secs(20))
            .send()
            .await
            .expect("response headers")
    }

    fn adapter(&self) -> HttpProviderEffectAdapter {
        let uri = self.url.strip_suffix("/response").expect("fixture URI");
        HttpProviderEffectAdapter::new(super::tests::attested_fixture_config(
            uri,
            "response-body-contract",
            3,
            17,
        ))
        .expect("attested fixture adapter")
    }
}

impl Drop for HeldResponse {
    fn drop(&mut self) {
        let _ = self.release.send(());
        if let Some(worker) = self.worker.take() {
            let result = worker.join();
            if !thread::panicking() {
                result.expect("response server completion");
            }
        }
    }
}

#[tokio::test]
async fn declared_oversized_body_is_rejected_before_body_arrives() {
    let peer = HeldResponse::start(
        b"HTTP/1.1 200 OK\r\nContent-Length: 65537\r\nConnection: close\r\n\r\n".to_vec(),
    );
    let response = peer.response().await;
    let result = tokio::time::timeout(
        Duration::from_secs(5),
        HttpProviderEffectAdapter::body(response),
    )
    .await;
    drop(peer);
    assert_eq!(
        result.expect("reject oversized headers without body or EOF"),
        None
    );
}

#[tokio::test]
async fn chunked_oversized_body_is_rejected_before_eof() {
    let mut prefix =
        b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n10000\r\n"
            .to_vec();
    prefix.extend(std::iter::repeat_n(b'x', 65_536));
    prefix.extend_from_slice(b"\r\n1\r\nx\r\n");
    let peer = HeldResponse::start(prefix);
    let response = peer.response().await;
    let result = tokio::time::timeout(
        Duration::from_secs(5),
        HttpProviderEffectAdapter::body(response),
    )
    .await;
    drop(peer);
    assert_eq!(result.expect("reject accumulated excess without EOF"), None);
}

#[tokio::test]
async fn exact_limit_body_is_accepted_without_connection_close() {
    let payload = vec![b'x'; 65_536];
    let mut prefix =
        b"HTTP/1.1 200 OK\r\nContent-Length: 65536\r\nConnection: close\r\n\r\n".to_vec();
    prefix.extend_from_slice(&payload);
    let peer = HeldResponse::start(prefix);
    let response = peer.response().await;
    let result = tokio::time::timeout(
        Duration::from_secs(5),
        HttpProviderEffectAdapter::body(response),
    )
    .await;
    drop(peer);
    assert_eq!(result.expect("complete exact-limit body"), Some(payload));
}

#[tokio::test]
async fn chunked_exact_limit_body_is_accepted_without_connection_close() {
    let payload = vec![b'x'; 65_536];
    let mut prefix =
        b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n".to_vec();
    for chunk in payload.chunks(16_384) {
        prefix.extend_from_slice(b"4000\r\n");
        prefix.extend_from_slice(chunk);
        prefix.extend_from_slice(b"\r\n");
    }
    prefix.extend_from_slice(b"0\r\n\r\n");
    let peer = HeldResponse::start(prefix);
    let response = peer.response().await;
    let result = tokio::time::timeout(
        Duration::from_secs(5),
        HttpProviderEffectAdapter::body(response),
    )
    .await;
    drop(peer);
    assert_eq!(
        result.expect("complete chunked exact-limit body"),
        Some(payload)
    );
}

#[tokio::test]
async fn oversized_successful_dispatch_remains_unknown() {
    let peer = HeldResponse::start(
        b"HTTP/1.1 200 OK\r\nContent-Length: 65537\r\nConnection: close\r\n\r\n".to_vec(),
    );
    let adapter = peer.adapter();
    let intent = super::tests::intent();
    let result = tokio::time::timeout(
        Duration::from_secs(5),
        adapter.dispatch_with_payload(&intent, b"payload"),
    )
    .await;
    drop(peer);
    assert_eq!(
        result.expect("oversized dispatch remains indeterminate"),
        ProviderEffectDispatch::Unknown,
    );
}

#[tokio::test]
async fn oversized_successful_lookup_remains_unknown() {
    let peer = HeldResponse::start(
        b"HTTP/1.1 200 OK\r\nContent-Length: 65537\r\nConnection: close\r\n\r\n".to_vec(),
    );
    let adapter = peer.adapter();
    let intent = super::tests::intent();
    let result =
        tokio::time::timeout(Duration::from_secs(5), adapter.lookup_for_intent(&intent)).await;
    drop(peer);
    assert_eq!(
        result.expect("oversized success cannot establish an acknowledgement"),
        ProviderEffectLookup::Unknown,
    );
}

#[tokio::test]
async fn oversized_not_found_lookup_preserves_not_found() {
    let peer = HeldResponse::start(
        b"HTTP/1.1 404 Not Found\r\nContent-Length: 65537\r\nConnection: close\r\n\r\n".to_vec(),
    );
    let adapter = peer.adapter();
    let intent = super::tests::intent();
    let result =
        tokio::time::timeout(Duration::from_secs(5), adapter.lookup_for_intent(&intent)).await;
    drop(peer);
    assert_eq!(
        result.expect("explicit not-found status retains its existing meaning"),
        ProviderEffectLookup::NotFound,
    );
}
