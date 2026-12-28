//! A real local proxy that forwards only to one explicitly owned fixture origin.

use std::io;
use std::net::SocketAddr;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio::task::JoinHandle;
use tokio::task::JoinSet;
use url::Url;

pub struct HttpConnectProxy {
    uri: String,
    connect_targets: Arc<Mutex<Vec<SocketAddr>>>,
    forwarded_requests: Arc<AtomicUsize>,
    errors: Arc<Mutex<Vec<String>>>,
    task: JoinHandle<io::Result<()>>,
}

impl HttpConnectProxy {
    pub async fn start(origin: SocketAddr, virtual_hosts: &[&str]) -> io::Result<Self> {
        let listener = TcpListener::bind("127.0.0.1:0").await?;
        let uri = format!("http://{}", listener.local_addr()?);
        let virtual_hosts = virtual_hosts
            .iter()
            .map(|host| (*host).to_string())
            .collect::<Vec<_>>();
        let connect_targets = Arc::new(Mutex::new(Vec::new()));
        let forwarded_requests = Arc::new(AtomicUsize::new(0));
        let errors = Arc::new(Mutex::new(Vec::new()));
        let task = {
            let connect_targets = Arc::clone(&connect_targets);
            let forwarded_requests = Arc::clone(&forwarded_requests);
            let errors = Arc::clone(&errors);
            tokio::spawn(async move {
                let mut connections = JoinSet::<io::Result<()>>::new();
                loop {
                    tokio::select! {
                        accepted = listener.accept() => {
                            let (mut downstream, _) = match accepted {
                                Ok(accepted) => accepted,
                                Err(error) => {
                                    errors.lock().map_err(|error| io::Error::other(error.to_string()))?.push(error.to_string());
                                    break;
                                }
                            };
                            let virtual_hosts = virtual_hosts.clone();
                            let connect_targets = Arc::clone(&connect_targets);
                            let forwarded_requests = Arc::clone(&forwarded_requests);
                            connections.spawn(async move {
                                let mut bytes = Vec::new();
                                while !bytes.ends_with(b"\r\n\r\n") {
                                    if bytes.len() >= 16 * 1024 {
                                        return Err(io::Error::other("fixture proxy header limit exceeded"));
                                    }
                                    let byte = match downstream.read_u8().await {
                                        Ok(byte) => byte,
                                        Err(error) if bytes.is_empty() && error.kind() == io::ErrorKind::UnexpectedEof => return Ok(()),
                                        Err(error) => return Err(error),
                                    };
                                    bytes.push(byte);
                                }
                                let headers = std::str::from_utf8(&bytes).map_err(io::Error::other)?;
                                let mut lines = headers.split("\r\n");
                                let first = lines.next().ok_or_else(|| io::Error::other("missing proxy request"))?;
                                let mut parts = first.split_whitespace();
                                let method = parts.next().ok_or_else(|| io::Error::other("missing proxy method"))?;
                                let target = parts.next().ok_or_else(|| io::Error::other("missing proxy target"))?;
                                let version = parts.next().ok_or_else(|| io::Error::other("missing proxy version"))?;
                                if parts.next().is_some() || !matches!(version, "HTTP/1.0" | "HTTP/1.1") {
                                    return Err(io::Error::other("invalid proxy request line"));
                                }
                                let mut upstream;
                                if method == "CONNECT" {
                                    let selected: SocketAddr = target.parse().map_err(io::Error::other)?;
                                    if selected != origin {
                                        downstream.write_all(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").await?;
                                        return Err(io::Error::other("CONNECT did not select the owned numeric origin"));
                                    }
                                    upstream = TcpStream::connect(selected).await?;
                                    downstream.write_all(b"HTTP/1.1 200 Connection Established\r\n\r\n").await?;
                                    connect_targets.lock().map_err(|error| io::Error::other(error.to_string()))?.push(selected);
                                } else {
                                    // Ordinary MCP traffic still uses an absolute-form HTTP
                                    // proxy request. Map its named fixture only to this origin.
                                    let target = Url::parse(target).map_err(io::Error::other)?;
                                    let own_origin = target.origin().ascii_serialization() == format!("http://{origin}");
                                    let virtual_origin = target.host_str().is_some_and(|host| {
                                        virtual_hosts.iter().any(|allowed| allowed == host)
                                    }) && target.port_or_known_default() == Some(80);
                                    if target.scheme() != "http"
                                        || !target.username().is_empty()
                                        || target.password().is_some()
                                        || !(own_origin || virtual_origin)
                                    {
                                        downstream.write_all(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").await?;
                                        return Err(io::Error::other("HTTP proxy target is outside the fixture"));
                                    }
                                    let path = match target.query() {
                                        Some(query) => format!("{}?{query}", target.path()),
                                        None => target.path().to_string(),
                                    };
                                    let mut rewritten = format!("{method} {path} {version}\r\n");
                                    for line in lines {
                                        if line.is_empty() {
                                            break;
                                        }
                                        let (name, _) = line.split_once(':')
                                            .ok_or_else(|| io::Error::other("invalid proxy header"))?;
                                        if name.eq_ignore_ascii_case("proxy-authorization")
                                            || name.eq_ignore_ascii_case("proxy-connection")
                                        {
                                            continue;
                                        }
                                        rewritten.push_str(line);
                                        rewritten.push_str("\r\n");
                                    }
                                    rewritten.push_str("\r\n");
                                    upstream = TcpStream::connect(origin).await?;
                                    upstream.write_all(rewritten.as_bytes()).await?;
                                    forwarded_requests.fetch_add(1, Ordering::SeqCst);
                                }
                                match tokio::io::copy_bidirectional(&mut downstream, &mut upstream).await {
                                    Ok(_) => Ok(()),
                                    Err(error) if matches!(error.kind(), io::ErrorKind::BrokenPipe | io::ErrorKind::ConnectionReset) => Ok(()),
                                    Err(error) => Err(error),
                                }
                            });
                        }
                        completed = connections.join_next(), if !connections.is_empty() => {
                            match completed {
                                Some(Ok(Ok(()))) | None => {}
                                Some(Ok(Err(error))) => errors.lock().map_err(|error| io::Error::other(error.to_string()))?.push(error.to_string()),
                                Some(Err(error)) => errors.lock().map_err(|error| io::Error::other(error.to_string()))?.push(error.to_string()),
                            }
                        }
                    }
                }
                Ok(())
            })
        };
        Ok(Self {
            uri,
            connect_targets,
            forwarded_requests,
            errors,
            task,
        })
    }

    pub fn uri(&self) -> &str {
        &self.uri
    }

    pub fn observations(&self) -> io::Result<(Vec<SocketAddr>, usize, Vec<String>)> {
        Ok((
            self.connect_targets
                .lock()
                .map_err(|error| io::Error::other(error.to_string()))?
                .clone(),
            self.forwarded_requests.load(Ordering::SeqCst),
            self.errors
                .lock()
                .map_err(|error| io::Error::other(error.to_string()))?
                .clone(),
        ))
    }
}

impl Drop for HttpConnectProxy {
    fn drop(&mut self) {
        // The accept task owns its JoinSet and all active proxy connections.
        self.task.abort();
    }
}
