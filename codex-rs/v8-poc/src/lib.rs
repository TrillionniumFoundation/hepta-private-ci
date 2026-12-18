//! Bazel-wired proof-of-concept crate reserved for future V8 experiments.

/// Returns the Bazel label for this proof-of-concept crate.
#[must_use]
pub fn bazel_target() -> &'static str {
    "//codex-rs/v8-poc:v8-poc"
}

/// Returns the embedded V8 version.
#[must_use]
pub fn embedded_v8_version() -> &'static str {
    v8::V8::get_version()
}

/// Returns whether the linked V8 library was built with the in-process sandbox.
#[must_use]
pub fn linked_v8_has_sandbox() -> bool {
    unsafe extern "C" {
        fn v8__V8__IsSandboxEnabled() -> bool;
    }

    // `rusty_v8` exposes this symbol for its own sandbox verification tests.
    unsafe { v8__V8__IsSandboxEnabled() }
}

#[cfg(test)]
mod tests {
    use pretty_assertions::assert_eq;
    use std::sync::Once;

    use super::bazel_target;

    fn initialize_v8() {
        static INIT: Once = Once::new();

        INIT.call_once(|| {
            v8::V8::initialize_platform(v8::new_default_platform(0, false).make_shared());
            v8::V8::initialize();
            // Prime the process-wide sandbox allocator before allowing parallel isolates.
            drop(v8::new_default_allocator());
        });
    }

    fn evaluate_expression(expression: &str) -> String {
        initialize_v8();

        let isolate = &mut v8::Isolate::new(Default::default());
        v8::scope!(let scope, isolate);

        let context = v8::Context::new(scope, Default::default());
        let scope = &mut v8::ContextScope::new(scope, context);
        let source = v8::String::new(scope, expression).expect("expression should be valid UTF-8");
        let script = v8::Script::compile(scope, source, None).expect("expression should compile");
        let result = script.run(scope).expect("expression should evaluate");

        result.to_rust_string_lossy(scope)
    }

    #[test]
    fn exposes_expected_bazel_target() {
        assert_eq!(bazel_target(), "//codex-rs/v8-poc:v8-poc");
    }

    #[test]
    fn exposes_embedded_v8_version() {
        assert!(!super::embedded_v8_version().is_empty());
    }

    #[derive(Debug, Eq, PartialEq)]
    enum SandboxContractError {
        FeatureRequiresSandbox,
        ExpectedSandbox,
        ExpectedNoSandbox,
        InvalidExpectation,
    }

    fn sandbox_contract(
        linked: bool,
        required_by_feature: bool,
        expected: Option<&str>,
    ) -> Result<(), SandboxContractError> {
        if required_by_feature && !linked {
            return Err(SandboxContractError::FeatureRequiresSandbox);
        }
        match expected {
            None => Ok(()),
            Some("true") if linked => Ok(()),
            Some("false") if !linked => Ok(()),
            Some("true") => Err(SandboxContractError::ExpectedSandbox),
            Some("false") => Err(SandboxContractError::ExpectedNoSandbox),
            Some(_) => Err(SandboxContractError::InvalidExpectation),
        }
    }

    #[test]
    fn sandbox_feature_matches_linked_v8() {
        // Cargo can enable v8's sandbox through another workspace dependency
        // without enabling this crate's forwarding feature. That local feature
        // requires a sandbox when present; its absence does not forbid one.
        // Artifact lanes pin either polarity independently of feature unification.
        let expected = std::env::var_os("CODEX_V8_EXPECT_SANDBOX");
        let expected = expected.as_deref().map(|value| {
            value
                .to_str()
                .expect("CODEX_V8_EXPECT_SANDBOX must be valid UTF-8")
        });
        assert_eq!(
            sandbox_contract(
                super::linked_v8_has_sandbox(),
                cfg!(feature = "sandbox"),
                expected,
            ),
            Ok(()),
        );
    }

    #[test]
    fn sandbox_contract_preserves_both_artifact_polarities() {
        use SandboxContractError::ExpectedNoSandbox;
        use SandboxContractError::ExpectedSandbox;
        use SandboxContractError::FeatureRequiresSandbox;
        use SandboxContractError::InvalidExpectation;

        let cases = [
            (false, false, None, Ok(())),
            (true, false, None, Ok(())),
            (true, true, None, Ok(())),
            (false, true, None, Err(FeatureRequiresSandbox)),
            (true, false, Some("true"), Ok(())),
            (false, false, Some("false"), Ok(())),
            (false, false, Some("true"), Err(ExpectedSandbox)),
            (true, false, Some("false"), Err(ExpectedNoSandbox)),
            (true, true, Some("false"), Err(ExpectedNoSandbox)),
            (true, false, Some("TRUE"), Err(InvalidExpectation)),
            (false, false, Some(""), Err(InvalidExpectation)),
        ];
        for (linked, required_by_feature, expected, wanted) in cases {
            assert_eq!(
                sandbox_contract(linked, required_by_feature, expected),
                wanted,
                "linked={linked}, required_by_feature={required_by_feature}, expected={expected:?}",
            );
        }
    }

    #[test]
    fn evaluates_integer_addition() {
        assert_eq!(evaluate_expression("1 + 2"), "3");
    }

    #[test]
    fn evaluates_string_concatenation() {
        assert_eq!(evaluate_expression("'hello ' + 'world'"), "hello world");
    }

    #[test]
    fn parses_crdtp_dispatchable_messages() {
        let cbor = v8::crdtp::json_to_cbor(br#"{"id":7,"method":"Runtime.evaluate","params":{}}"#)
            .expect("JSON should convert to CBOR");
        let dispatchable = v8::crdtp::Dispatchable::new(&cbor);

        assert!(dispatchable.ok());
        assert_eq!(dispatchable.call_id(), 7);
        assert_eq!(dispatchable.method(), b"Runtime.evaluate");
    }
}
