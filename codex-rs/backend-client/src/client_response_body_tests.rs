use super::AddCreditsNudgeCreditType;
use super::Client;
use super::RequestError;
use codex_http_client::HttpClientFactory;
use codex_http_client::HttpError;
use codex_http_client::OutboundProxyPolicy;
use http::StatusCode;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::io::Read;
use std::io::Write;
use std::net::Shutdown;
use std::thread::JoinHandle;
use std::time::Duration;
use std::time::Instant;

fn raw_response_client(
    status: &str,
    declared_length: usize,
    body: &str,
) -> (Client, JoinHandle<String>) {
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(/*nonblocking*/ true).unwrap();
    let address = listener.local_addr().unwrap();
    let response = format!(
        "HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {declared_length}\r\nConnection: close\r\n\r\n{body}"
    );
    let server = std::thread::spawn(move || {
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 5);
        let mut stream = loop {
            match listener.accept() {
                Ok((stream, _)) => break stream,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    assert!(Instant::now() < deadline, "HTTP fixture accept timed out");
                    std::thread::sleep(Duration::from_millis(/*millis*/ 2));
                }
                Err(error) => panic!("HTTP fixture accept failed: {error}"),
            }
        };
        stream.set_nonblocking(/*nonblocking*/ false).unwrap();
        stream
            .set_read_timeout(Some(Duration::from_secs(/*secs*/ 2)))
            .unwrap();
        stream
            .set_write_timeout(Some(Duration::from_secs(/*secs*/ 2)))
            .unwrap();
        let mut request = Vec::new();
        let mut buffer = [0_u8; 1024];
        loop {
            let count = stream.read(&mut buffer).unwrap();
            assert!(count > 0, "HTTP fixture request ended before its body");
            assert!(request.len() + count <= 8192, "HTTP fixture request too large");
            request.extend_from_slice(&buffer[..count]);
            let Some(headers_end) = request.windows(/*size*/ 4).position(|bytes| bytes == b"\r\n\r\n")
            else {
                continue;
            };
            let headers = std::str::from_utf8(&request[..headers_end]).unwrap();
            let content_length = headers
                .lines()
                .find_map(|line| {
                    let (name, value) = line.split_once(':')?;
                    name.eq_ignore_ascii_case("content-length")
                        .then(|| value.trim().parse::<usize>().unwrap())
                })
                .unwrap_or(0);
            if request.len() >= headers_end + 4 + content_length {
                break;
            }
        }
        stream.write_all(response.as_bytes()).unwrap();
        stream.flush().unwrap();
        stream.shutdown(Shutdown::Write).unwrap();
        String::from_utf8(request).unwrap()
    });
    let client = Client::new(
        format!("http://{address}"),
        HttpClientFactory::new(OutboundProxyPolicy::ReqwestDefault),
    );
    (client, server)
}

fn has_http_source(error: &(dyn Error + 'static)) -> bool {
    let mut current = Some(error);
    while let Some(error) = current {
        if error.is::<HttpError>() {
            return true;
        }
        current = error.source();
    }
    false
}

#[tokio::test]
async fn ordinary_request_preserves_the_truncated_body_cause() {
    let (client, server) =
        raw_response_client("200 OK", /*declared_length*/ 100, "{");
    let outcome = client.get_accounts_check().await;
    let request = server.join().unwrap();
    assert!(request.starts_with("GET /api/codex/accounts/check HTTP/1.1\r\n"));
    let error = outcome.unwrap_err();
    assert!(has_http_source(error.as_ref()));
    assert!(
        error
            .to_string()
            .starts_with("Failed reading response body for GET ")
    );
}

#[tokio::test]
async fn detailed_request_preserves_truncated_body_cause_and_received_status() {
    for (status_line, status) in [
        ("200 OK", StatusCode::OK),
        ("401 Unauthorized", StatusCode::UNAUTHORIZED),
        ("429 Too Many Requests", StatusCode::TOO_MANY_REQUESTS),
    ] {
        let (client, server) =
            raw_response_client(status_line, /*declared_length*/ 100, "{");
        let outcome = client
            .send_add_credits_nudge_email(AddCreditsNudgeCreditType::Credits)
            .await;
        let request = server.join().unwrap();
        assert!(request.starts_with("POST "));
        assert!(request.ends_with(r#"{"credit_type":"credits"}"#));
        let error = outcome.unwrap_err();
        assert_eq!(error.status(), Some(status));
        assert_eq!(
            error.is_unauthorized(),
            status == StatusCode::UNAUTHORIZED
        );
        assert!(has_http_source(&error));
    }
}

#[tokio::test]
async fn complete_detailed_responses_keep_success_and_status_behavior() {
    let (client, server) =
        raw_response_client("204 No Content", /*declared_length*/ 0, "");
    let outcome = client
        .send_add_credits_nudge_email(AddCreditsNudgeCreditType::Credits)
        .await;
    server.join().unwrap();
    outcome.unwrap();

    let body = "cooldown";
    let (client, server) =
        raw_response_client("429 Too Many Requests", body.len(), body);
    let outcome = client
        .send_add_credits_nudge_email(AddCreditsNudgeCreditType::Credits)
        .await;
    server.join().unwrap();
    let error = outcome.unwrap_err();
    assert_eq!(error.status(), Some(StatusCode::TOO_MANY_REQUESTS));
    match error {
        RequestError::UnexpectedStatus {
            method,
            status,
            content_type,
            body: actual_body,
            ..
        } => {
            assert_eq!(method, "POST");
            assert_eq!(status, StatusCode::TOO_MANY_REQUESTS);
            assert_eq!(content_type, "application/json");
            assert_eq!(actual_body, body);
        }
        other => panic!("complete error response changed representation: {other:?}"),
    }
}

#[test]
fn errors_without_a_received_response_do_not_gain_a_status() {
    let error = RequestError::Other(anyhow::anyhow!("pre-response failure"));
    assert_eq!(error.status(), None);
    assert!(!error.is_unauthorized());
}
