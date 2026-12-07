#![forbid(unsafe_code)]
//! A qualification entry point calling the unchanged public browser transport.

#[cfg(target_arch = "wasm32")]
mod browser {
    use hepta_control_core::error::ControlError;
    use hepta_control_web::transport::SameOriginHttpTransport;
    use serde_json::Value;
    use serde_json::json;
    use std::rc::Rc;
    use wasm_bindgen::prelude::*;
    use web_sys::AbortSignal;

    const MAX_INPUT_BYTES: usize = 128 * 1024;

    fn error_value(error: ControlError) -> Value {
        json!({
            "kind": "error",
            "code": error.code.as_str(),
            "message": error.code.message(),
            "retryable": error.retryable,
            "request_dispatched": error.request_dispatched,
            "details": error.details,
        })
    }

    /// Return the actual transport result; bridge/setup faults reject the promise.
    #[wasm_bindgen]
    pub async fn qualify_transport(
        base: String,
        api: String,
        input_json: String,
        csrf: Option<String>,
        timeout_ms: u32,
        signal: Option<AbortSignal>,
    ) -> Result<String, JsValue> {
        if input_json.len() > MAX_INPUT_BYTES {
            return Err(JsValue::from_str(
                "qualification input exceeds bridge limit",
            ));
        }
        let input: Value = serde_json::from_str(&input_json)
            .map_err(|_| JsValue::from_str("qualification input is not JSON"))?;
        let csrf_provider = Rc::new(move || csrf.clone());
        let result = match SameOriginHttpTransport::new(&base, csrf_provider, timeout_ms) {
            Err(error) => error_value(error),
            Ok(transport) => {
                let result = match api.as_str() {
                    "construct" => Ok(json!({ "endpoint": transport.endpoint() })),
                    "read" => transport.read_snapshot(&input, signal).await,
                    "request" => transport.request("qualification", &input, signal).await,
                    "lookup" => transport.lookup(&input, signal).await,
                    "connect" => transport.connect(&input, signal).await,
                    _ => return Err(JsValue::from_str("unknown qualification API")),
                };
                match result {
                    Ok(value) => json!({ "kind": "success", "value": value }),
                    Err(error) => error_value(error),
                }
            }
        };
        serde_json::to_string(&result)
            .map_err(|_| JsValue::from_str("qualification result serialization failed"))
    }
}
