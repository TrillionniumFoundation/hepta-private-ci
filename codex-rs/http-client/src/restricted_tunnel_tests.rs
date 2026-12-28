use std::io::ErrorKind;
use std::net::SocketAddr;
use std::time::Duration;

use pretty_assertions::assert_eq;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::TcpListener;
use tokio::net::TcpStream;

use super::ClientRouteClass;
use super::HttpClientFactory;
use super::OutboundProxyPolicy;
use super::SystemProxyDecision;
use super::cache_system_proxy_decision;
use crate::HttpAddressPolicy;
use crate::HttpAddressPolicyError;
use crate::RouteAwareClientPool;
use crate::RouteAwareRequestError;

async fn read_headers(stream: &mut TcpStream) -> String {
    let mut bytes = Vec::new();
    while !bytes.ends_with(b"\r\n\r\n") {
        assert!(bytes.len() < 16 * 1024);
        bytes.push(stream.read_u8().await.unwrap());
    }
    String::from_utf8(bytes).unwrap()
}

fn header<'a>(headers: &'a str, name: &str) -> Option<&'a str> {
    headers
        .lines()
        .filter_map(|line| line.split_once(':'))
        .find(|(key, _)| key.eq_ignore_ascii_case(name))
        .map(|(_, value)| value.trim())
}

fn configured_pool(url: &str, proxy: SocketAddr) -> RouteAwareClientPool {
    cache_system_proxy_decision(
        url,
        SystemProxyDecision::Proxy {
            url: format!("http://{proxy}"),
        },
    );
    RouteAwareClientPool::new_without_request_logging(
        HttpClientFactory::new(OutboundProxyPolicy::RespectSystemProxy),
        ClientRouteClass::Auth,
    )
}

async fn forward_one_tunnel(proxy: &TcpListener, origin: SocketAddr) -> String {
    let (mut downstream, _) = proxy.accept().await.unwrap();
    let connect = read_headers(&mut downstream).await;
    assert_eq!(
        connect.lines().next(),
        Some(format!("CONNECT {origin} HTTP/1.1").as_str())
    );
    assert_eq!(header(&connect, "host"), Some(origin.to_string().as_str()));
    assert_eq!(header(&connect, "authorization"), None);
    assert_eq!(header(&connect, "x-api-key"), None);
    let mut upstream = TcpStream::connect(origin).await.unwrap();
    downstream
        .write_all(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        .await
        .unwrap();
    tokio::io::copy_bidirectional(&mut downstream, &mut upstream)
        .await
        .unwrap();
    connect
}

#[tokio::test]
async fn restricted_connect_preserves_origin_body_and_keeps_proxy_credentials_on_connect() {
    let origin = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let origin_addr = origin.local_addr().unwrap();
    let proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{origin_addr}/token?kept=yes");
    let pool = configured_pool(&url, proxy.local_addr().unwrap());
    let policy = HttpAddressPolicy::from_configured_resource(&url).unwrap();
    let serving = async {
        let (mut socket, _) = origin.accept().await.unwrap();
        let headers = read_headers(&mut socket).await;
        assert_eq!(
            headers.lines().next(),
            Some("POST /token?kept=yes HTTP/1.1")
        );
        assert_eq!(
            header(&headers, "host"),
            Some(origin_addr.to_string().as_str())
        );
        assert_eq!(
            header(&headers, "authorization"),
            Some("Bearer origin-only")
        );
        assert_eq!(header(&headers, "x-api-key"), Some("resource-key"));
        assert_eq!(header(&headers, "proxy-authorization"), None);
        assert_eq!(header(&headers, "accept"), Some("*/*"));
        let mut body = vec![
            0;
            header(&headers, "content-length")
                .unwrap()
                .parse::<usize>()
                .unwrap()
        ];
        socket.read_exact(&mut body).await.unwrap();
        assert_eq!(body, b"grant_type=authorization_code");
        socket
            .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\nConnection: close\r\n\r\nhello")
            .await
            .unwrap();
    };
    let requesting = async {
        let response = pool
            .post(&url)
            .header("Authorization", "Bearer origin-only")
            .header("X-Api-Key", "resource-key")
            .header("Proxy-Authorization", "Basic proxy-only")
            .body("grant_type=authorization_code")
            .timeout(Duration::from_secs(2))
            .send_restricted(&policy)
            .await
            .unwrap();
        assert_eq!(response.url().as_str(), url);
        assert_eq!(response.status(), http::StatusCode::OK);
        assert_eq!(response.bytes().await.unwrap().as_ref(), b"hello");
    };
    let (connect, (), ()) = tokio::time::timeout(Duration::from_secs(3), async {
        tokio::join!(forward_one_tunnel(&proxy, origin_addr), serving, requesting)
    })
    .await
    .unwrap();
    assert_eq!(
        header(&connect, "proxy-authorization"),
        Some("Basic proxy-only")
    );
    assert_eq!(
        proxy.into_std().unwrap().accept().unwrap_err().kind(),
        ErrorKind::WouldBlock
    );
}

#[tokio::test]
async fn restricted_connect_refuses_a_new_local_origin_before_contacting_the_proxy() {
    let origin = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    origin.set_nonblocking(true).unwrap();
    let proxy = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    proxy.set_nonblocking(true).unwrap();
    let url = format!("http://{}/private", origin.local_addr().unwrap());
    let pool = configured_pool(&url, proxy.local_addr().unwrap());
    let policy = HttpAddressPolicy::from_configured_resource("https://public.example/mcp").unwrap();
    let result = pool
        .get(&url)
        .timeout(Duration::from_secs(1))
        .send_restricted(&policy)
        .await;
    assert!(matches!(
        result,
        Err(RouteAwareRequestError::AddressPolicy(
            HttpAddressPolicyError::DestinationDenied
        ))
    ));
    assert_eq!(proxy.accept().unwrap_err().kind(), ErrorKind::WouldBlock);
    assert_eq!(origin.accept().unwrap_err().kind(), ErrorKind::WouldBlock);
}

#[tokio::test]
async fn restricted_connect_rejects_proxy_407_without_direct_fallback_or_retry() {
    let origin = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    origin.set_nonblocking(true).unwrap();
    let proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}/metadata", origin.local_addr().unwrap());
    let pool = configured_pool(&url, proxy.local_addr().unwrap());
    let policy = HttpAddressPolicy::from_configured_resource(&url).unwrap();
    let serving = async {
        let (mut socket, _) = proxy.accept().await.unwrap();
        let connect = read_headers(&mut socket).await;
        assert_eq!(
            connect.lines().next(),
            Some(format!("CONNECT {} HTTP/1.1", origin.local_addr().unwrap()).as_str())
        );
        socket.write_all(b"HTTP/1.1 407 Proxy Authentication Required\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").await.unwrap();
    };
    let requesting = async {
        let error = pool
            .get(&url)
            .timeout(Duration::from_secs(1))
            .send_restricted(&policy)
            .await
            .unwrap_err();
        assert_eq!(
            error.status(),
            Some(http::StatusCode::PROXY_AUTHENTICATION_REQUIRED)
        );
        assert_eq!(
            error.failure_class(),
            Some(crate::RouteFailureClass::ProxyAuthenticationRequired)
        );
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
async fn restricted_connect_revalidates_redirects_and_does_not_forward_proxy_credentials() {
    let origin = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let origin_addr = origin.local_addr().unwrap();
    let denied = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    denied.set_nonblocking(true).unwrap();
    let proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{origin_addr}/start");
    let pool = configured_pool(&url, proxy.local_addr().unwrap());
    cache_system_proxy_decision(
        &format!("http://{origin_addr}/same"),
        SystemProxyDecision::Proxy {
            url: format!("http://{}", proxy.local_addr().unwrap()),
        },
    );
    let policy = HttpAddressPolicy::from_configured_resource(&url).unwrap();
    let proxying = async {
        let first = forward_one_tunnel(&proxy, origin_addr).await;
        let second = forward_one_tunnel(&proxy, origin_addr).await;
        for connect in [first, second] {
            assert_eq!(
                header(&connect, "proxy-authorization"),
                Some("Basic gateway-only")
            );
        }
    };
    let serving = async {
        let mut requests = Vec::new();
        for location in [
            "/same".to_string(),
            format!("http://{}/denied", denied.local_addr().unwrap()),
        ] {
            let (mut socket, _) = origin.accept().await.unwrap();
            let headers = read_headers(&mut socket).await;
            assert_eq!(
                header(&headers, "authorization"),
                Some("Bearer same-origin")
            );
            assert_eq!(header(&headers, "proxy-authorization"), None);
            requests.push(headers.lines().next().unwrap().to_string());
            socket.write_all(format!("HTTP/1.1 302 Found\r\nLocation: {location}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").as_bytes()).await.unwrap();
        }
        assert_eq!(requests, ["GET /start HTTP/1.1", "GET /same HTTP/1.1"]);
    };
    let requesting = async {
        let error = pool
            .get(&url)
            .header("Authorization", "Bearer same-origin")
            .header("Proxy-Authorization", "Basic gateway-only")
            .timeout(Duration::from_secs(2))
            .send_restricted(&policy)
            .await
            .unwrap_err();
        assert!(matches!(
            error,
            RouteAwareRequestError::AddressPolicy(HttpAddressPolicyError::DestinationDenied)
        ));
    };
    tokio::time::timeout(Duration::from_secs(3), async {
        tokio::join!(proxying, serving, requesting);
    })
    .await
    .unwrap();
    assert_eq!(denied.accept().unwrap_err().kind(), ErrorKind::WouldBlock);
    assert_eq!(
        proxy.into_std().unwrap().accept().unwrap_err().kind(),
        ErrorKind::WouldBlock
    );
}

#[tokio::test]
async fn restricted_connect_route_change_never_reuses_the_previous_proxy_credential() {
    let origin = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let origin_addr = origin.local_addr().unwrap();
    let first_proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let second_proxy = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let second_proxy_addr = second_proxy.local_addr().unwrap();
    let url = format!("http://{origin_addr}/start");
    let pool = configured_pool(&url, first_proxy.local_addr().unwrap());
    let policy = HttpAddressPolicy::from_configured_resource(&url).unwrap();
    let serving = async {
        for index in 0..2 {
            let (mut socket, _) = origin.accept().await.unwrap();
            let headers = read_headers(&mut socket).await;
            assert_eq!(
                header(&headers, "authorization"),
                Some("Bearer resource-only")
            );
            assert_eq!(header(&headers, "proxy-authorization"), None);
            if index == 0 {
                assert_eq!(headers.lines().next(), Some("GET /start HTTP/1.1"));
                cache_system_proxy_decision(
                    &format!("http://{origin_addr}/next"),
                    SystemProxyDecision::Proxy {
                        url: format!("http://user:pass@{second_proxy_addr}"),
                    },
                );
                socket.write_all(b"HTTP/1.1 302 Found\r\nLocation: /next\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").await.unwrap();
            } else {
                assert_eq!(headers.lines().next(), Some("GET /next HTTP/1.1"));
                socket
                    .write_all(
                        b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\nConnection: close\r\n\r\ndone",
                    )
                    .await
                    .unwrap();
            }
        }
    };
    let requesting = async {
        let response = pool
            .get(&url)
            .header("Authorization", "Bearer resource-only")
            .header("Proxy-Authorization", "Basic first-proxy-only")
            .timeout(Duration::from_secs(2))
            .send_restricted(&policy)
            .await
            .unwrap();
        assert_eq!(response.bytes().await.unwrap().as_ref(), b"done");
    };
    let (first, second, (), ()) = tokio::time::timeout(Duration::from_secs(3), async {
        tokio::join!(
            forward_one_tunnel(&first_proxy, origin_addr),
            forward_one_tunnel(&second_proxy, origin_addr),
            serving,
            requesting,
        )
    })
    .await
    .unwrap();
    assert_eq!(
        header(&first, "proxy-authorization"),
        Some("Basic first-proxy-only")
    );
    assert_eq!(
        header(&second, "proxy-authorization"),
        Some("Basic dXNlcjpwYXNz")
    );
    assert_eq!(
        first_proxy.into_std().unwrap().accept().unwrap_err().kind(),
        ErrorKind::WouldBlock
    );
    assert_eq!(
        second_proxy
            .into_std()
            .unwrap()
            .accept()
            .unwrap_err()
            .kind(),
        ErrorKind::WouldBlock
    );
}

#[path = "restricted_tunnel_deadline_tests.rs"]
mod deadline_tests;
