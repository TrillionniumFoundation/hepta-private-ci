use codex_protocol::models::FunctionCallOutputContentItem;
use codex_protocol::protocol::TruncationPolicy;
use std::io::BufRead;
use std::io::{self};

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.expect("fixture input must be readable");
        let value: serde_json::Value = serde_json::from_str(&line).expect("fixture must be JSON");
        let id = value["id"].as_str().expect("fixture id must be text");
        let result = match value["operation"]
            .as_str()
            .expect("fixture operation must be text")
        {
            "text" => {
                let content = value["text"].as_str().expect("fixture text must be text");
                let policy: TruncationPolicy = serde_json::from_value(value["policy"].clone())
                    .expect("fixture policy must deserialize");
                serde_json::json!({
                    "id": id,
                    "formatted": output_owner::formatted_truncate_text(content, policy),
                    "truncated": output_owner::truncate_text(content, policy),
                })
            }
            "items" => {
                let items: Vec<FunctionCallOutputContentItem> =
                    serde_json::from_value(value["items"].clone())
                        .expect("fixture items must deserialize");
                let policy: TruncationPolicy = serde_json::from_value(value["policy"].clone())
                    .expect("fixture policy must deserialize");
                let (items, original_tokens) =
                    output_owner::formatted_truncate_text_content_items_with_policy(&items, policy);
                serde_json::json!({"id":id, "items":items, "original_tokens":original_tokens})
            }
            "signed" => {
                let bytes = value["bytes"]
                    .as_i64()
                    .expect("signed fixture must fit i64");
                serde_json::json!({"id":id, "tokens":output_owner::approx_tokens_from_byte_count_i64(bytes)})
            }
            operation => panic!("unknown fixture operation: {operation}"),
        };
        println!(
            "{}",
            serde_json::to_string(&result).expect("observation must serialize")
        );
    }
}
