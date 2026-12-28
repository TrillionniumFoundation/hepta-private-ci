include!("../../../hia/cargo_build.rs");

fn main() {
    link_native("output_item_budget");
    link_native("output_text_helpers");
}
