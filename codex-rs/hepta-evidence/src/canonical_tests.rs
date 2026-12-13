use serde_json::Value;

use super::canonical_json;

#[test]
fn nested_objects_have_stable_bytes_without_reordering_arrays() {
    let expected =
        br#"{"a":[{"a":1,"b":2},{"c":"line\nquote\"","z":false}],"m":{"a":{},"z":[]},"z":null}"#;
    for source in [
        r#"{"z":null,"a":[{"b":2,"a":1},{"z":false,"c":"line\nquote\""}],"m":{"z":[],"a":{}}}"#,
        r#"{"m":{"a":{},"z":[]},"a":[{"a":1,"b":2},{"c":"line\nquote\"","z":false}],"z":null}"#,
    ] {
        let value: Value = serde_json::from_str(source).expect("valid nested JSON");
        assert_eq!(
            canonical_json(&value).expect("canonical JSON"),
            expected.to_vec()
        );
    }
}
