include!("../../../hia/cargo_build.rs");

fn main() {
    link_native("assistant_text");
    link_native("stream_text_helpers");
    link_native("citation_stream_parser");
    link_native("proposed_plan_parser");
    link_native("utf8_stream");
    link_native("inline_hidden_tag");
}
