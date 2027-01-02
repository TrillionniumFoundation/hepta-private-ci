use super::from_slice;
use super::from_slice_strict;
use super::from_str;
use super::from_str_strict;
use super::scalar_mapping;
use super::scalar_mapping_strict;
use super::validate;
use super::validate_strict;
use pretty_assertions::assert_eq;
use serde::Deserialize;

#[test]
fn arbitrary_mapping_keys_do_not_hide_string_fields() {
    let actual = scalar_mapping(
        "? [one, two]\n: ignored\n? {nested: key}\n: ignored\n7: ignored\ntrue: ignored\nnull: ignored\nname: demo\ndescription: ' a document '\n",
    )
    .unwrap();
    assert_eq!(
        actual,
        Some(vec![
            ("name".to_string(), Some("demo".to_string())),
            ("description".to_string(), Some("a document".to_string())),
        ])
    );
}

#[test]
fn scalar_resolution_keeps_yaml12_and_number_rendering() {
    let actual = scalar_mapping(
        "a: yes\nb: OFF\nc: True\nd: FALSE\ne: 0x10\nf: 1.0\ng: .NaN\nh: -.Inf\ni: null\nj: ' null '\nk: !!str 0x10\nl: -0.0\n",
    )
    .unwrap()
    .unwrap();
    let expected = [
        ("a", Some("yes")),
        ("b", Some("OFF")),
        ("c", Some("true")),
        ("d", Some("false")),
        ("e", Some("16")),
        ("f", Some("1.0")),
        ("g", Some(".nan")),
        ("h", Some("-.inf")),
        ("i", None),
        ("j", Some("null")),
        ("k", Some("0x10")),
        ("l", Some("-0.0")),
    ]
    .map(|(key, value)| (key.to_string(), value.map(str::to_string)))
    .to_vec();
    assert_eq!(actual, expected);
}

#[test]
fn application_tags_survive_until_scalar_selection() {
    let actual = scalar_mapping(
        "!root\n!key name: demo\ndescription: !secret hidden\narray: !items [a, b]\nmap: !entry {a: b}\nordinary: !!str visible\n",
    )
    .unwrap();
    assert_eq!(
        actual,
        Some(vec![
            ("name".to_string(), Some("demo".to_string())),
            ("description".to_string(), None),
            ("array".to_string(), None),
            ("map".to_string(), None),
            ("ordinary".to_string(), Some("visible".to_string())),
        ])
    );
}

#[test]
fn anchors_work_without_implicitly_expanding_merge_keys() {
    assert_eq!(
        scalar_mapping("defaults: &defaults {description: inherited}\n<<: *defaults\nname: &name demo\ncopy: *name\n").unwrap(),
        Some(vec![
            ("defaults".to_string(), None),
            ("<<".to_string(), None),
            ("name".to_string(), Some("demo".to_string())),
            ("copy".to_string(), Some("demo".to_string())),
        ])
    );
}

#[test]
fn malformed_and_duplicate_nested_values_fail_the_whole_document() {
    for input in [
        "name: demo\nname: other\n",
        "ignored: [{a: 1, a: 2}]\nname: demo\n",
        "name: demo\n---\nname: second\n",
        "ignored: [unterminated\n",
        "ignored: *undefined\n",
    ] {
        assert!(validate(input).is_err(), "accepted invalid input: {input}");
        assert!(
            scalar_mapping(input).is_err(),
            "accepted invalid input: {input}"
        );
    }
    assert_eq!(scalar_mapping("[one, two]").unwrap(), None);
    assert_eq!(scalar_mapping("null").unwrap(), None);
}

#[derive(Debug, Deserialize, PartialEq)]
struct Manifest {
    name: String,
    description: String,
}

#[test]
fn typed_manifests_and_utf8_slices_share_the_same_parser() {
    let input = "name: demo\ndescription: |\n  line one\n  line two\n";
    let expected = Manifest {
        name: "demo".to_string(),
        description: "line one\nline two\n".to_string(),
    };
    assert_eq!(from_str::<Manifest>(input).unwrap(), expected);
    assert_eq!(from_slice::<Manifest>(input.as_bytes()).unwrap(), expected);
    assert!(from_slice::<Manifest>(&[0xff, 0xfe]).is_err());
    assert!(from_str::<Manifest>("name: demo\ndescription: [wrong]").is_err());
}

#[test]
fn untrusted_metadata_rejects_tags_in_keys_roots_and_ignored_values() {
    #[derive(Debug, serde::Deserialize)]
    struct Metadata {
        name: String,
    }

    assert_eq!(
        super::from_str_untrusted::<Metadata>("name: reviewer")
            .expect("ordinary metadata")
            .name,
        "reviewer"
    );
    for source in [
        "!metadata\nname: reviewer",
        "!metadata name: reviewer",
        "name: !metadata reviewer",
        "name: reviewer\nextra: !metadata ignored",
        "name: reviewer\nextra:\n  nested: !metadata ignored",
        "name: reviewer\nextra: [!metadata ignored]",
        "name: reviewer\n[non, string]: !metadata ignored",
        "name: reviewer\nextra: !<tag:example.com,2026:metadata> ignored",
    ] {
        assert!(
            super::from_str_untrusted::<Metadata>(source).is_err(),
            "{source}"
        );
        assert!(
            super::from_slice_untrusted::<Metadata>(source.as_bytes()).is_err(),
            "{source}"
        );
        assert!(super::validate_untrusted(source).is_err(), "{source}");
        assert!(super::scalar_mapping_untrusted(source).is_err(), "{source}");
    }
}

#[test]
fn untrusted_scalar_mapping_keeps_compatibility_values_and_duplicate_checks() {
    let source = "name: 42\ndescription: .nan\n[non, string]: ignored\nflag: true\ntext: NO";
    assert_eq!(
        super::scalar_mapping_untrusted(source).expect("ordinary scalar mapping"),
        Some(vec![
            ("name".to_string(), Some("42".to_string())),
            ("description".to_string(), Some(".nan".to_string())),
            ("flag".to_string(), Some("true".to_string())),
            ("text".to_string(), Some("NO".to_string())),
        ])
    );
    for source in [
        "name: reviewer\nextra: {same: one, same: two}",
        "name: one\nname: two",
    ] {
        assert!(super::validate_untrusted(source).is_err(), "{source}");
        assert!(super::scalar_mapping_untrusted(source).is_err(), "{source}");
    }
}

#[test]
fn parser_error_classification_preserves_tag_and_duplicate_key_failures() {
    for source in ["value: Build for AWS: ECS", "[next,@supabase/ssr]"] {
        let error = super::validate_untrusted(source).expect_err("parser failure");
        assert!(super::is_parser_error(&error), "{source}: {error}");
    }
    for source in [
        "value: !secret hidden",
        "value: first\nvalue: second\n",
        "value: *missing",
    ] {
        let error = super::validate_untrusted(source).expect_err("semantic failure");
        assert!(!super::is_parser_error(&error), "{source}: {error}");
    }
    assert!(super::validate_untrusted("value: [key: value]").is_ok());
}

#[test]
fn strict_entrypoints_reject_unsupported_tags_on_root_keys_values_and_ignored_fields() {
    for input in [
        "!custom\nname: demo\ndescription: visible\n",
        "!custom name: demo\ndescription: visible\n",
        "name: demo\ndescription: !custom hidden\n",
        "name: demo\ndescription: visible\nignored: !custom [hidden]\n",
    ] {
        assert!(from_str_strict::<Manifest>(input).is_err(), "{input}");
        assert!(
            from_slice_strict::<Manifest>(input.as_bytes()).is_err(),
            "{input}"
        );
        assert!(validate_strict(input).is_err(), "{input}");
        assert!(scalar_mapping_strict(input).is_err(), "{input}");
    }
}

#[test]
fn strict_entrypoints_preserve_standard_tags_aliases_and_literal_scalar_compatibility() {
    let input = "name: &name !!str 0123\ndescription: *name\n";
    let expected = Manifest {
        name: "0123".to_string(),
        description: "0123".to_string(),
    };
    assert_eq!(from_str_strict::<Manifest>(input).unwrap(), expected);
    assert_eq!(
        from_slice_strict::<Manifest>(input.as_bytes()).unwrap(),
        expected
    );
    validate_strict(input).unwrap();
    assert_eq!(
        scalar_mapping_strict(input).unwrap(),
        scalar_mapping(input).unwrap()
    );
    assert_eq!(
        scalar_mapping_strict("name: NO\ndescription: 0x10\n").unwrap(),
        scalar_mapping("name: NO\ndescription: 0x10\n").unwrap()
    );
}
