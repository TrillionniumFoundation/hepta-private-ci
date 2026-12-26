//! Source-bound qualification of the actual AWS login DPoP implementation.
#![allow(dead_code)]

mod login {
    // Exact provider name from the unchanged upstream login module.
    const PROVIDER_NAME: &str = "Login";

    mod token {
        include!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../codex-rs/third_party/aws-config-1.12.0/src/login/token.rs"
        ));
    }

    mod dpop {
        // build.rs borrows the actual Current production module. Its separate
        // full-provider port suite stays registered and tested in aws-config.
        // All five local upstream tests and four original oracle cases run here.
        include!(concat!(env!("OUT_DIR"), "/current_dpop.rs"));
    }

    #[cfg(test)]
    #[path = "dpop_migration_tests.rs"]
    mod migration_tests;
}
