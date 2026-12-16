include!("../../../hia/cargo_build.rs");

fn main() {
    if std::env::var_os("CARGO_FEATURE_WIRE_NEGOTIATION").is_some() {
        link_native("wire_negotiation");
    }
    if std::env::var_os("CARGO_FEATURE_WIRE_FRAME").is_some() {
        link_native("wire_frame");
    }
    if std::env::var_os("CARGO_FEATURE_TYPES_FIXED").is_some() {
        link_native("types_fixed");
    }
    if std::env::var_os("CARGO_FEATURE_TYPES_IDENTITY").is_some() {
        link_native("types_identity");
    }
}
