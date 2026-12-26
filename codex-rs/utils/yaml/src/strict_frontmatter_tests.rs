use super::strict_frontmatter_mapping;
use pretty_assertions::assert_eq;

#[test]
fn strict_frontmatter_refuses_explicit_root_and_field_tags() {
    for input in [
        "!root {name: demo}\n",
        "!!map {name: demo}\n",
        "name: !local demo\n",
        "name: !!str demo\n",
        "name: !!binary ZGVtbw==\n",
    ] {
        assert!(
            strict_frontmatter_mapping(input).is_err(),
            "accepted explicit metadata tag: {input}"
        );
    }
}

#[test]
fn strict_frontmatter_preserves_plain_aliases_and_non_string_keys() {
    assert_eq!(
        strict_frontmatter_mapping(
            "? [one, two]\n: ignored\nname: &name demo\ncopy: *name\nnumber: 16\nempty: null\nitems: [one, two]\n",
        )
        .unwrap(),
        Some(vec![
            ("name".to_string(), Some("demo".to_string())),
            ("copy".to_string(), Some("demo".to_string())),
            ("number".to_string(), Some("16".to_string())),
            ("empty".to_string(), None),
            ("items".to_string(), None),
        ]),
    );
    assert!(strict_frontmatter_mapping("name: demo\nname: duplicate\n").is_err());
    assert!(strict_frontmatter_mapping("name: *missing\n").is_err());
}
