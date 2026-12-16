include!("../../../hia/cargo_build.rs");

fn main() {
    if std::env::var_os("CARGO_FEATURE_WIRE_NEGOTIATION").is_some() {
        link_native("wire_negotiation");
    }
}
