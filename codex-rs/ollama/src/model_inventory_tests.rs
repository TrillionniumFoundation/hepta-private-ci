use super::OllamaClient;
use pretty_assertions::assert_eq;
use std::io;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::ResponseTemplate;
use wiremock::matchers::method;
use wiremock::matchers::path;

#[tokio::test]
async fn non_success_inventory_is_not_a_successful_empty_list() {
    for (status, status_text) in [
        (401_u16, "401 Unauthorized"),
        (404_u16, "404 Not Found"),
        (500_u16, "500 Internal Server Error"),
    ] {
        let server = MockServer::start().await;
        Mock::given(method("GET"))
            .and(path("/api/tags"))
            .respond_with(
                ResponseTemplate::new(status)
                    .set_body_json(serde_json::json!({"models": []})),
            )
            .expect(/*r*/ 1)
            .mount(&server)
            .await;

        let client = OllamaClient::from_host_root(server.uri());
        let error = client
            .fetch_models()
            .await
            .expect_err("failed inventory must not become a successful empty list");

        assert_eq!(
            (error.kind(), error.to_string()),
            (
                io::ErrorKind::Other,
                format!("Failed to fetch models: {status_text}"),
            )
        );
        server.verify().await;
    }
}

#[tokio::test]
async fn successful_empty_inventory_remains_a_successful_empty_list() {
    let server = MockServer::start().await;
    let status = 200_u16;
    Mock::given(method("GET"))
        .and(path("/api/tags"))
        .respond_with(
            ResponseTemplate::new(status).set_body_json(serde_json::json!({"models": []})),
        )
        .expect(/*r*/ 1)
        .mount(&server)
        .await;

    let client = OllamaClient::from_host_root(server.uri());
    let models = client.fetch_models().await.expect("fetch empty inventory");

    assert_eq!(models, Vec::<String>::new());
    server.verify().await;
}
