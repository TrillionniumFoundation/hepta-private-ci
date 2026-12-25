use super::*;
use pretty_assertions::assert_eq;

#[test]
fn command_frontmatter_accepts_one_scalar_description_only() {
    assert_eq!(
        parse_command_description("description: bounded helper\n"),
        Ok(Some("bounded helper".to_string()))
    );
    assert_eq!(
        parse_command_description("description: [unsafe, shape]\n"),
        Err(InvalidCommandFrontmatter)
    );
    assert_eq!(
        parse_command_description("description:\n  nested: mapping\n"),
        Err(InvalidCommandFrontmatter)
    );
    assert_eq!(
        parse_command_description("description: original\ndescription: forged\n"),
        Err(InvalidCommandFrontmatter),
        "duplicate command description cannot be resolved by taking the last field"
    );
    assert_eq!(
        parse_command_description("description: [unterminated\n"),
        Err(InvalidCommandFrontmatter)
    );
}

#[test]
fn command_frontmatter_preserves_shared_yaml_tag_key_and_alias_compatibility() {
    assert_eq!(
        parse_command_description(
            "!root\n!key description: !!str ' bounded helper '\n? [one, two]\n: ignored\nunrelated: !secret hidden\n",
        ),
        Ok(Some("bounded helper".to_string()))
    );
    assert_eq!(
        parse_command_description("source: &d bounded-helper\ndescription: *d\n"),
        Ok(Some("bounded-helper".to_string()))
    );
}

#[test]
fn command_frontmatter_rejects_application_tag_hidden_by_alias() {
    let raw = "hidden: &tagged !secret shadow\ndescription: *tagged";
    assert_eq!(
        parse_command_description(raw),
        Err(InvalidCommandFrontmatter),
        "{raw}"
    );
}
