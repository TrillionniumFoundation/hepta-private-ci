use pretty_assertions::assert_eq;

use super::*;

#[test]
fn lifecycle_decode_errors_are_typed_and_do_not_echo_the_notification() {
    for method in [
        "turn/started",
        "item/started",
        "item/completed",
        "turn/completed",
    ] {
        let error = app_server_event_from_notification(JSONRPCNotification {
            method: method.into(),
            params: None,
        })
        .unwrap_err();
        assert_eq!(error.kind(), ErrorKind::InvalidData);
        assert_eq!(
            error.to_string(),
            format!("malformed critical App Server lifecycle notification: {method}")
        );
    }
    let extension = app_server_event_from_notification(JSONRPCNotification {
        method: "future/extension".into(),
        params: None,
    })
    .unwrap();
    assert!(extension.is_none());
}
