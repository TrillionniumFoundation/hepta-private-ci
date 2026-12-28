//! One request over an HTTP CONNECT tunnel to the policy-selected numeric peer.
//!
//! The proxy never receives a destination name to resolve. Dropping the request
//! or response drops the connection owner; no detached tunnel or retry remains.

use std::io;
use std::net::IpAddr;
use std::net::SocketAddr;

use bytes::Bytes;
use futures::stream;
use http::HeaderValue;
use http::Method;
use http::StatusCode;
use http::Version;
use http::header::ACCEPT;
use http::header::HOST;
use http::header::PROXY_AUTHORIZATION;
use http_body_util::BodyExt;
use http_body_util::Empty;
use hyper::body::Incoming;
use hyper::client::conn::http1;
use hyper_util::client::proxy::matcher::Intercept;
use hyper_util::rt::TokioIo;
use reqwest::ResponseBuilderExt;
use reqwest::dns::Resolve;
use tokio::net::TcpStream;
use tokio::task::JoinHandle;
use tokio::time::Instant;

use super::HttpClientBuilder;
use crate::HttpAddressPolicyError;
use crate::HttpClient;
use crate::RouteAwareRequestError;
use crate::address_policy::RestrictedResolver;
use crate::client::trace_headers;

pub(crate) enum RestrictedClient {
    Direct(HttpClient),
    Tunnel(Box<RestrictedTunnel>),
}

/// Actual selected endpoint and authorization, including TransportDefault.
/// A fresh environment/PAC decision cannot inherit the previous proxy's header.
#[derive(PartialEq)]
pub(crate) enum RestrictedRoute {
    Direct,
    HttpProxy {
        uri: http::Uri,
        authorization: Option<HeaderValue>,
    },
}

pub(crate) struct RestrictedTunnel {
    pub(super) builder: HttpClientBuilder,
    pub(super) proxy: Intercept,
    pub(super) resolver: RestrictedResolver,
}

struct ConnectionOwner(JoinHandle<Result<(), hyper::Error>>);

impl Drop for ConnectionOwner {
    fn drop(&mut self) {
        self.0.abort();
    }
}

struct ResponseBody {
    incoming: Incoming,
    _connection: ConnectionOwner,
    deadline: Option<Instant>,
}

impl RestrictedTunnel {
    pub(crate) async fn send(
        self,
        mut request: reqwest::Request,
        deadline: Option<Instant>,
    ) -> Result<reqwest::Response, RouteAwareRequestError> {
        let Self {
            builder,
            proxy,
            resolver,
        } = self;
        let url = request.url().clone();
        if url.scheme() != "http"
            || proxy.uri().scheme_str() != Some("http")
            || !matches!(request.version(), Version::HTTP_10 | Version::HTTP_11)
        {
            return Err(HttpAddressPolicyError::ProxyUnsupported.into());
        }

        // Match reqwest's precedence: explicit request headers, then configured
        // defaults, then the transport's default Accept header.
        if let Some(defaults) = &builder.default_headers {
            for (name, value) in defaults {
                if let http::header::Entry::Vacant(entry) = request.headers_mut().entry(name) {
                    entry.insert(value.clone());
                }
            }
        }
        request
            .headers_mut()
            .entry(ACCEPT)
            .or_insert(HeaderValue::from_static("*/*"));
        request.headers_mut().extend(trace_headers());
        let authorization = request
            .headers_mut()
            .remove(PROXY_AUTHORIZATION)
            .or_else(|| proxy.basic_auth().cloned());
        // Existing cookie stores explicitly reject every non-HTTPS URL.
        // This HTTP-only transport therefore neither reads nor writes those jars.
        let mut origin_request: http::Request<reqwest::Body> = request.try_into()?;
        let origin_authority = origin_request
            .uri()
            .authority()
            .ok_or(HttpAddressPolicyError::InvalidDestination)?
            .as_str()
            .to_owned();
        origin_request.headers_mut().entry(HOST).or_insert(
            HeaderValue::from_str(&origin_authority)
                .map_err(|_| HttpAddressPolicyError::InvalidDestination)?,
        );
        let path = origin_request
            .uri()
            .path_and_query()
            .map(http::uri::PathAndQuery::as_str)
            .unwrap_or("/")
            .parse::<http::Uri>()
            .map_err(|_| HttpAddressPolicyError::InvalidDestination)?;
        *origin_request.uri_mut() = path;

        let establishing = async {
            let host = url
                .host_str()
                .ok_or(HttpAddressPolicyError::InvalidDestination)?;
            let port = url
                .port_or_known_default()
                .ok_or(HttpAddressPolicyError::InvalidDestination)?;
            // resolver_for classified literals under the same original resource
            // capability. A literal address has no DNS second step.
            let peer = match host
                .trim_start_matches('[')
                .trim_end_matches(']')
                .parse::<IpAddr>()
            {
                Ok(ip) => SocketAddr::new(ip, port),
                Err(_) => {
                    let name = host
                        .parse()
                        .map_err(|_| HttpAddressPolicyError::InvalidDestination)?;
                    let mut addresses =
                        resolver.resolve(name).await.map_err(|error| match error
                            .downcast::<HttpAddressPolicyError>(
                        ) {
                            Ok(policy) => RouteAwareRequestError::AddressPolicy(*policy),
                            Err(error) => {
                                RouteAwareRequestError::RestrictedTransport(io::Error::other(error))
                            }
                        })?;
                    let mut peer = addresses
                        .next()
                        .ok_or(HttpAddressPolicyError::NoPermittedAddress)?;
                    peer.set_port(port);
                    peer
                }
            };
            let proxy_host = proxy
                .uri()
                .host()
                .ok_or(HttpAddressPolicyError::ProxyUnsupported)?
                .trim_start_matches('[')
                .trim_end_matches(']');
            let proxy_port = proxy.uri().port_u16().unwrap_or(80);
            let socket = TcpStream::connect((proxy_host, proxy_port))
                .await
                .map_err(RouteAwareRequestError::RestrictedTransport)?;
            let (mut sender, connection) = http1::Builder::new()
                .max_buf_size(64 * 1024)
                .handshake::<_, Empty<Bytes>>(TokioIo::new(socket))
                .await
                .map_err(|error| {
                    RouteAwareRequestError::RestrictedTransport(io::Error::other(error))
                })?;
            let owner = ConnectionOwner(tokio::spawn(connection.with_upgrades()));
            let authority = peer.to_string();
            let mut connect = http::Request::builder()
                .method(Method::CONNECT)
                .uri(authority.as_str())
                .header(HOST, authority.as_str());
            if let Some(authorization) = authorization {
                connect = connect.header(PROXY_AUTHORIZATION, authorization);
            }
            let connect = connect.body(Empty::<Bytes>::new()).map_err(|_| {
                RouteAwareRequestError::Build("invalid restricted CONNECT request".to_string())
            })?;
            let response = sender.send_request(connect).await.map_err(|error| {
                RouteAwareRequestError::RestrictedTransport(io::Error::other(error))
            })?;
            if response.status() != StatusCode::OK {
                return Err(RouteAwareRequestError::ProxyConnect(response.status()));
            }
            let tunnel = hyper::upgrade::on(response).await.map_err(|error| {
                RouteAwareRequestError::RestrictedTransport(io::Error::other(error))
            })?;
            // Upgrade transferred the exact socket to this request.
            drop(owner);
            Ok::<_, RouteAwareRequestError>(tunnel)
        };
        // send_restricted also surrounds this future with the request's original
        // absolute deadline. The shorter optional limit covers DNS and CONNECT.
        let tunnel = match builder.connect_timeout {
            Some(limit) => tokio::time::timeout(limit, establishing)
                .await
                .map_err(|_| RouteAwareRequestError::Timeout)??,
            None => establishing.await?,
        };
        let (mut sender, connection) =
            http1::handshake::<_, reqwest::Body>(tunnel)
                .await
                .map_err(|error| {
                    RouteAwareRequestError::RestrictedTransport(io::Error::other(error))
                })?;
        let owner = ConnectionOwner(tokio::spawn(connection));
        let response = sender.send_request(origin_request).await.map_err(|error| {
            RouteAwareRequestError::RestrictedTransport(io::Error::other(error))
        })?;
        let (parts, incoming) = response.into_parts();
        let state = ResponseBody {
            incoming,
            _connection: owner,
            deadline,
        };
        let body = stream::try_unfold(state, |mut state| async move {
            loop {
                let frame = match state.deadline {
                    Some(deadline) => tokio::time::timeout_at(deadline, state.incoming.frame())
                        .await
                        .map_err(|_| {
                            io::Error::new(
                                io::ErrorKind::TimedOut,
                                "restricted response deadline elapsed",
                            )
                        })?,
                    None => state.incoming.frame().await,
                };
                match frame {
                    Some(Ok(frame)) => {
                        if let Ok(data) = frame.into_data() {
                            return Ok::<_, io::Error>(Some((data, state)));
                        }
                    }
                    Some(Err(error)) => return Err(io::Error::other(error)),
                    None => return Ok(None),
                }
            }
        });
        let mut response = http::Response::builder()
            .status(parts.status)
            .version(parts.version)
            .url(url)
            .body(reqwest::Body::wrap_stream(body))
            .map_err(|_| {
                RouteAwareRequestError::Build("invalid restricted HTTP response".to_string())
            })?;
        *response.headers_mut() = parts.headers;
        response.extensions_mut().extend(parts.extensions);
        Ok(response.into())
    }
}
