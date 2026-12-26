use super::Kind;
use super::Node as Value;
use super::typed_options;
use serde::de::Visitor;
use super::from_str;
use super::typed_options as options;
use serde::Deserialize;
use std::collections::BTreeMap;

#[derive(Debug, Deserialize, PartialEq)]
struct Strings {
    description: Option<String>,
    path: String,
}

#[test]
fn metadata_strings_keep_scalar_text_and_explicit_tagged_null() {
    assert_eq!(
        from_str::<Strings>("description: !str null\npath: !!int hello").unwrap(),
        Strings {
            description: Some("null".to_owned()),
            path: "hello".to_owned(),
        }
    );
    assert_eq!(
        from_str::<Strings>("description: null\npath: 007").unwrap(),
        Strings {
            description: None,
            path: "007".to_owned(),
        }
    );
}

#[test]
fn port_and_manifest_version_retain_integer_style_and_range_rules() {
    for text in ["'7'", "\"7\"", "!!int '7'", "007", "1.0", "-1"] {
        assert!(from_str::<u16>(text).is_err(), "{text}");
        assert!(from_str::<u32>(text).is_err(), "{text}");
    }
    for text in ["7", "+7", "0x7", "0o7", "0b111", "!int 7"] {
        assert_eq!(from_str::<u16>(text).unwrap(), 7, "{text}");
        assert_eq!(from_str::<u32>(text).unwrap(), 7, "{text}");
    }
    assert_eq!(from_str::<u16>("65535").unwrap(), u16::MAX);
    assert!(from_str::<u16>("65536").is_err());
    assert_eq!(from_str::<u32>("4294967295").unwrap(), u32::MAX);
    assert!(from_str::<u32>("4294967296").is_err());
}

#[derive(Debug, Deserialize, PartialEq)]
#[serde(rename_all = "lowercase")]
enum Product {
    #[serde(alias = "CODEX")]
    Codex,
    #[serde(alias = "CHATGPT")]
    Chatgpt,
}

#[test]
fn product_enum_preserves_scalar_and_tagged_unit_rules() {
    for text in ["codex", "CODEX", "!!int codex", "!codex null", "!CODEX ~"] {
        assert_eq!(from_str::<Product>(text).unwrap(), Product::Codex);
    }
    for text in [
        "{codex: null}",
        "! codex",
        "!codex true",
        "!codex ''",
        "!codex []",
    ] {
        assert!(from_str::<Product>(text).is_err(), "{text}");
    }
}

#[test]
fn dynamic_numbers_keep_legacy_categories_and_overflow_behavior() {
    assert_eq!(from_legacy_node("007").unwrap().as_str(), Some("007"));
    assert_eq!(from_legacy_node("1e999").unwrap().as_str(), Some("1e999"));
    assert!(from_legacy_node("18446744073709551616").is_err());
    assert!(from_legacy_node("!!float 1e999").is_err());
    assert!(matches!(
        from_legacy_node(".nan").unwrap().kind,
        Kind::Scalar(ref text) if text == ".nan"
    ));
}

#[test]
fn mappings_keep_key_equivalence_and_the_target_duplicate_policy() {
    for text in [
        ".nan: first\n.NaN: second",
        "0.0: first\n-0.0: second",
        "? {a: 1, b: 2}\n: first\n? {b: 2, a: 1}\n: second",
        "!custom 1: first\n!<!!custom> 1: second",
    ] {
        assert!(from_legacy_node(text).is_err(), "{text}");
    }
    let map = from_legacy_node("1: integer\n1.0: float").unwrap();
    assert_eq!(map.as_mapping().unwrap().len(), 2);
    assert_eq!(
        from_str::<BTreeMap<String, String>>("key: first\nkey: second").unwrap(),
        BTreeMap::from([("key".to_owned(), "second".to_owned())])
    );
}

#[test]
fn aliases_preserve_local_tags_and_values() {
    let value = from_legacy_node("seed: &a !int '001'\ncopy: *a").unwrap();
    let map = value.as_mapping().unwrap();
    assert_eq!(
        map.get(&Value::test_string("seed".to_owned())),
        map.get(&Value::test_string("copy".to_owned()))
    );
    let seed = map.get(&Value::test_string("seed".to_owned())).unwrap();
    assert_eq!(seed.as_str(), Some("001"));
    assert!(seed.application_tag.is_some());
}

#[test]
fn empty_documents_and_tagged_empty_nodes_keep_their_distinction() {
    assert!(from_str::<String>("").is_err());
    assert_eq!(from_str::<String>("---").unwrap(), "");
    assert_eq!(from_str::<String>("~").unwrap(), "~");
    assert_eq!(from_str::<String>("--- !!str").unwrap(), "");
    assert!(from_str::<Vec<String>>("---").unwrap().is_empty());
    assert!(
        from_str::<BTreeMap<String, String>>("---")
            .unwrap()
            .is_empty()
    );
    assert!(from_legacy_node("--- !local").unwrap().application_tag.is_some());
}

#[test]
fn depth_budget_returns_errors_before_stack_exhaustion() {
    std::thread::Builder::new()
        .stack_size(2 * 1024 * 1024)
        .spawn(|| {
            for (open, close) in [
                ("[", "]"),
                ("!local [", "]"),
                ("{x: ", "}"),
                ("!local {x: ", "}"),
            ] {
                let allowed = format!("{}x{}", open.repeat(64), close.repeat(64));
                let denied = format!("{}x{}", open.repeat(65), close.repeat(65));
                from_legacy_node(&allowed).unwrap();
                let error = from_legacy_node(&denied).unwrap_err();
                assert!(error.to_string().contains("depth"), "{error}");
            }
        })
        .unwrap()
        .join()
        .unwrap();
}

#[test]
fn compatibility_dispatch_keeps_event_scalar_and_alias_budgets() {
    let mut limited = options();
    limited.budget.as_mut().unwrap().max_events = 2;
    assert!(serde_saphyr::from_str_with_options::<CompatibilityNode>("[a,b,c]", limited).is_err());
    let mut limited = typed_options();
    limited.budget.as_mut().unwrap().max_total_scalar_bytes = 0;
    assert!(serde_saphyr::from_str_with_options::<String>("---", limited).is_err());
    let mut limited = options();
    limited.alias_limits.max_total_replayed_events = 2;
    assert!(
        serde_saphyr::from_str_with_options::<CompatibilityNode>(
            "a: &a !local x\nb: *a\nc: *a\nd: *a",
            limited,
        )
        .is_err()
    );
    assert!(from_legacy_node("a: &a [*a]").is_err());
    assert!(from_legacy_node("a: *missing").is_err());
}

#[test]
fn malformed_encoding_and_multiple_documents_remain_errors() {
    assert!(from_legacy_node_slice(&[0xff, 0xff, 0xff]).is_err());
    assert!(from_legacy_node("a: 1\n---\nb: 2").is_err());
    assert!(from_legacy_node("[").is_err());
}

// Private observation adapter for the former Value test API. Production keeps Node private.
fn from_legacy_node(input: &str) -> Result<Value, super::Error> {
    serde_saphyr::from_str_with_options::<CompatibilityNode>(input, typed_options()).map(|node| node.0)
}

fn from_legacy_node_slice(input: &[u8]) -> Result<Value, super::Error> {
    serde_saphyr::from_slice_with_options::<CompatibilityNode>(input, typed_options()).map(|node| node.0)
}

// Parsing and budgets remain the actual compatibility deserializer's operations.
// This test-private visitor supplies the original Value target policy using Node.

struct CompatibilityNode(Value);

impl CompatibilityNode {
    fn from_kind(kind: Kind) -> Self {
        Self(Value {
            kind,
            application_tag: None,
            explicit_tag: false,
        })
    }
}

impl<'de> Deserialize<'de> for CompatibilityNode {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        deserializer.deserialize_any(CompatibilityNodeVisitor)
    }
}

struct CompatibilityNodeVisitor;

impl<'de> serde::de::Visitor<'de> for CompatibilityNodeVisitor {
    type Value = CompatibilityNode;

    fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("a YAML value")
    }

    fn visit_enum<A: serde::de::EnumAccess<'de>>(
        self,
        access: A,
    ) -> Result<Self::Value, A::Error> {
        use serde::de::VariantAccess;
        let (tag, value) = access.variant::<String>()?;
        let mut value = value.newtype_variant::<CompatibilityNode>()?;
        // The original Value stored unbang(tag), then Tag::eq/hash applied
        // unbang once more. Preserve exactly those two steps, not trim-all.
        fn unbang(tag: &str) -> &str {
            match tag.strip_prefix('!') {
                Some("") | None => tag,
                Some(rest) => rest,
            }
        }
        value.0.application_tag = Some(unbang(unbang(&tag)).to_owned());
        value.0.explicit_tag = true;
        Ok(value)
    }

    fn visit_unit<E: serde::de::Error>(self) -> Result<Self::Value, E> {
        super::NodeVisitor.visit_unit::<E>().map(CompatibilityNode::from_kind)
    }

    fn visit_none<E: serde::de::Error>(self) -> Result<Self::Value, E> {
        super::NodeVisitor.visit_none::<E>().map(CompatibilityNode::from_kind)
    }

    fn visit_bool<E: serde::de::Error>(self, value: bool) -> Result<Self::Value, E> {
        super::NodeVisitor.visit_bool::<E>(value).map(CompatibilityNode::from_kind)
    }

    fn visit_i64<E: serde::de::Error>(self, value: i64) -> Result<Self::Value, E> {
        super::NodeVisitor.visit_i64::<E>(value).map(CompatibilityNode::from_kind)
    }

    fn visit_u64<E: serde::de::Error>(self, value: u64) -> Result<Self::Value, E> {
        super::NodeVisitor.visit_u64::<E>(value).map(CompatibilityNode::from_kind)
    }

    fn visit_f64<E: serde::de::Error>(self, value: f64) -> Result<Self::Value, E> {
        super::NodeVisitor.visit_f64::<E>(value).map(CompatibilityNode::from_kind)
    }

    fn visit_str<E: serde::de::Error>(self, value: &str) -> Result<Self::Value, E> {
        super::NodeVisitor.visit_str::<E>(value).map(CompatibilityNode::from_kind)
    }

    fn visit_string<E: serde::de::Error>(self, value: String) -> Result<Self::Value, E> {
        super::NodeVisitor.visit_string::<E>(value).map(CompatibilityNode::from_kind)
    }

    fn visit_seq<A: serde::de::SeqAccess<'de>>(
        self,
        mut sequence: A,
    ) -> Result<Self::Value, A::Error> {
        let mut entries = Vec::new();
        while let Some(value) = sequence.next_element::<CompatibilityNode>()? {
            entries.push(value.0);
        }
        Ok(CompatibilityNode::from_kind(Kind::Sequence(entries)))
    }

    fn visit_map<A: serde::de::MapAccess<'de>>(
        self,
        mut mapping: A,
    ) -> Result<Self::Value, A::Error> {
        let mut entries = Vec::new();
        let mut keys = std::collections::HashSet::new();
        while let Some(key) = mapping.next_key::<CompatibilityNode>()? {
            if !keys.insert(key.0.identity()) {
                return Err(serde::de::Error::custom("duplicate entry in YAML map"));
            }
            let value = mapping.next_value::<CompatibilityNode>()?;
            entries.push((key.0, value.0));
        }
        Ok(CompatibilityNode::from_kind(Kind::Mapping(entries)))
    }
}


struct MappingView<'a>(&'a [(Value, Value)]);

impl MappingView<'_> {
    fn len(&self) -> usize {
        self.0.len()
    }

    fn get(&self, key: &Value) -> Option<&Value> {
        self.0
            .iter()
            .find(|(candidate, _)| candidate.identity() == key.identity())
            .map(|(_, value)| value)
    }
}

impl Value {
    fn test_string(value: String) -> Self {
        Self {
            kind: Kind::String(value),
            application_tag: None,
            explicit_tag: false,
        }
    }

    fn as_str(&self) -> Option<&str> {
        match &self.kind {
            Kind::String(value) => Some(value),
            _ => None,
        }
    }

    fn as_mapping(&self) -> Option<MappingView<'_>> {
        match &self.kind {
            Kind::Mapping(entries) => Some(MappingView(entries)),
            _ => None,
        }
    }
}

impl PartialEq for Value {
    fn eq(&self, other: &Self) -> bool {
        self.identity() == other.identity()
    }
}

struct DebugKind<'a>(&'a Kind);

impl std::fmt::Debug for DebugKind<'_> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self.0 {
            Kind::String(value) => f.debug_tuple("String").field(value).finish(),
            Kind::Scalar(value) => f.debug_tuple("Scalar").field(value).finish(),
            Kind::Mapping(value) => f.debug_tuple("Mapping").field(value).finish(),
            Kind::Sequence(value) => f.debug_tuple("Sequence").field(value).finish(),
            Kind::Null => f.write_str("Null"),
        }
    }
}

impl std::fmt::Debug for Value {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("Node")
            .field("kind", &DebugKind(&self.kind))
            .field("application_tag", &self.application_tag)
            .field("explicit_tag", &self.explicit_tag)
            .finish()
    }
}
