use super::*;
use pretty_assertions::assert_eq;

#[test]
fn command_frontmatter_accepts_one_scalar_description_only() {
    assert_eq!(
        parse_command_description("description: bounded helper\n"),
        Some("bounded helper".to_string())
    );
    assert_eq!(
        parse_command_description("description: [unsafe, shape]\n"),
        None
    );
    assert_eq!(
        parse_command_description("description:\n  nested: mapping\n"),
        None
    );
    assert_eq!(
        parse_command_description("description: original\ndescription: forged\n"),
        None,
        "duplicate command description cannot be resolved by taking the last field"
    );
    assert_eq!(
        parse_command_description("description: [unterminated\n"),
        None
    );
}
