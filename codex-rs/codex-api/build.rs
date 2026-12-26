include!("../../hia/cargo_build.rs");

fn main() {
    link_native("responses_dispatch");
    link_native("responses_stream_state");
    link_native("responses_websocket_state");
}
