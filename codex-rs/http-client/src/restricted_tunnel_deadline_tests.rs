use std::io::ErrorKind;
use std::time::Duration;

use pretty_assertions::assert_eq;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::TcpListener;

use super::SystemProxyDecision;
use super::cache_system_proxy_decision;
use super::configured_pool;
use super::forward_one_tunnel;
use super::read_headers;
use crate::ClientRouteClass;
use crate::HttpAddressPolicy;
use crate::HttpClientFactory;
use crate::OutboundProxyPolicy;
use crate::RouteAwareClientPool;

#[tokio::test]
async fn restricted_connect_withheld_ack_uses_the_original_request_deadline_and_closes_socket() {
    let origin = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    origin.set_nonblocking(true).unwrap();
    let proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}/metadata", origin.local_addr().unwrap());
    let pool = configured_pool(&url, proxy.local_addr().unwrap());
    let policy = HttpAddressPolicy::from_configured_resource(&url).unwrap();
    let serving = async {
        let (mut socket, _) = proxy.accept().await.unwrap();
        let connect = read_headers(&mut socket).await;
        assert!(connect.starts_with("CONNECT "));
        let mut byte = [0];
        assert_eq!(socket.read(&mut byte).await.unwrap(), 0);
    };
    let requesting = async {
        let error = pool
            .get(&url)
            .timeout(Duration::from_secs(1))
            .send_restricted(&policy)
            .await
            .unwrap_err();
        assert!(error.is_timeout());
    };
    tokio::time::timeout(Duration::from_secs(2), async {
        tokio::join!(serving, requesting);
    })
    .await
    .unwrap();
    assert_eq!(origin.accept().unwrap_err().kind(), ErrorKind::WouldBlock);
    assert_eq!(
        proxy.into_std().unwrap().accept().unwrap_err().kind(),
        ErrorKind::WouldBlock
    );
}

#[tokio::test]
async fn restricted_connect_respects_connect_budget_before_the_longer_request_budget() {
    let origin = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    origin.set_nonblocking(true).unwrap();
    let proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}/metadata", origin.local_addr().unwrap());
    cache_system_proxy_decision(
        &url,
        SystemProxyDecision::Proxy {
            url: format!("http://{}", proxy.local_addr().unwrap()),
        },
    );
    let pool = RouteAwareClientPool::with_connect_timeout(
        HttpClientFactory::new(OutboundProxyPolicy::RespectSystemProxy),
        ClientRouteClass::Auth,
        Duration::from_secs(1),
    );
    let policy = HttpAddressPolicy::from_configured_resource(&url).unwrap();
    let serving = async {
        let (mut socket, _) = proxy.accept().await.unwrap();
        let connect = read_headers(&mut socket).await;
        assert!(connect.starts_with("CONNECT "));
        let mut byte = [0];
        assert_eq!(socket.read(&mut byte).await.unwrap(), 0);
    };
    let requesting = async {
        let error = pool
            .get(&url)
            .timeout(Duration::from_secs(30))
            .send_restricted(&policy)
            .await
            .unwrap_err();
        assert!(error.is_timeout());
    };
    tokio::time::timeout(Duration::from_secs(2), async {
        tokio::join!(serving, requesting);
    })
    .await
    .unwrap();
    assert_eq!(origin.accept().unwrap_err().kind(), ErrorKind::WouldBlock);
}

#[tokio::test]
async fn restricted_connect_response_body_keeps_the_original_absolute_deadline() {
    let origin = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let origin_addr = origin.local_addr().unwrap();
    let proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{origin_addr}/token");
    let pool = configured_pool(&url, proxy.local_addr().unwrap());
    let policy = HttpAddressPolicy::from_configured_resource(&url).unwrap();
    let serving = async {
        let (mut socket, _) = origin.accept().await.unwrap();
        let request = read_headers(&mut socket).await;
        assert_eq!(request.lines().next(), Some("GET /token HTTP/1.1"));
        socket
            .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nh")
            .await
            .unwrap();
        let mut byte = [0];
        assert_eq!(socket.read(&mut byte).await.unwrap(), 0);
    };
    let requesting = async {
        let response = pool
            .get(&url)
            .timeout(Duration::from_secs(1))
            .send_restricted(&policy)
            .await
            .unwrap();
        assert_eq!(response.status(), http::StatusCode::OK);
        let error = response.bytes().await.unwrap_err();
        assert!(error.is_timeout(), "{error:?}");
    };
    tokio::time::timeout(Duration::from_secs(2), async {
        tokio::join!(forward_one_tunnel(&proxy, origin_addr), serving, requesting);
    })
    .await
    .unwrap();
}

#[tokio::test]
async fn dropping_restricted_connect_response_closes_the_live_tunnel() {
    let origin = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let origin_addr = origin.local_addr().unwrap();
    let proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{origin_addr}/token");
    let pool = configured_pool(&url, proxy.local_addr().unwrap());
    let policy = HttpAddressPolicy::from_configured_resource(&url).unwrap();
    let serving = async {
        let (mut socket, _) = origin.accept().await.unwrap();
        let request = read_headers(&mut socket).await;
        assert_eq!(request.lines().next(), Some("GET /token HTTP/1.1"));
        socket
            .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\n")
            .await
            .unwrap();
        let mut byte = [0];
        assert_eq!(socket.read(&mut byte).await.unwrap(), 0);
    };
    let requesting = async {
        let response = pool
            .get(&url)
            .timeout(Duration::from_secs(2))
            .send_restricted(&policy)
            .await
            .unwrap();
        assert_eq!(response.status(), http::StatusCode::OK);
        drop(response);
    };
    tokio::time::timeout(Duration::from_secs(3), async {
        tokio::join!(forward_one_tunnel(&proxy, origin_addr), serving, requesting);
    })
    .await
    .unwrap();
}
