//! Real Secret Service regressions for the explicit legacy-default entry.
//! Run with the existing vendor suite in a private D-Bus/Gnome Keyring session.
//! Unique synthetic identities keep these cases independent of caller credentials.

use std::collections::BTreeMap;
use std::collections::HashMap;
use std::sync::Arc;

use keyring_core::Error;
use keyring_core::Result;
use keyring_core::api::CredentialStoreApi;

use crate::Store;

#[derive(Debug, Eq, PartialEq, Ord, PartialOrd)]
struct ItemSnapshot {
    attributes: BTreeMap<String, String>,
    secret: Vec<u8>,
}

struct Fixture {
    store: Arc<Store>,
    name: String,
}

impl Fixture {
    fn new() -> Result<Self> {
        let suffix: String = std::iter::repeat_with(fastrand::alphanumeric)
            .take(/*n*/ 24)
            .collect();
        Ok(Self {
            store: Store::new()?,
            name: format!("hepta-legacy-default-{suffix}"),
        })
    }

    fn create(&self, extra: &[(&str, &str)], secret: &[u8]) -> Result<()> {
        let mut attributes = HashMap::from([
            ("service", self.name.as_str()),
            ("username", "legacy-test"),
        ]);
        attributes.extend(extra.iter().copied());
        self.store
            .ss
            .create_item("default", &self.name, attributes, secret)
    }

    fn expected(&self, extra: &[(&str, &str)], secret: &[u8]) -> ItemSnapshot {
        let mut attributes = BTreeMap::from([
            ("service".to_string(), self.name.clone()),
            ("username".to_string(), "legacy-test".to_string()),
        ]);
        attributes.extend(
            extra
                .iter()
                .map(|(key, value)| (key.to_string(), value.to_string())),
        );
        ItemSnapshot {
            attributes,
            secret: secret.to_vec(),
        }
    }

    fn snapshot(&self) -> Result<Vec<ItemSnapshot>> {
        let attributes = HashMap::from([
            ("service", self.name.as_str()),
            ("username", "legacy-test"),
        ]);
        let mut snapshots = Vec::new();
        for path in self.store.ss.find_matching_items(&attributes)? {
            snapshots.push(ItemSnapshot {
                attributes: self.store.ss.get_attributes(&path)?.into_iter().collect(),
                secret: self.store.ss.get_secret(&path)?,
            });
        }
        snapshots.sort();
        Ok(snapshots)
    }

    fn clear(&self) -> Result<()> {
        let attributes = HashMap::from([
            ("service", self.name.as_str()),
            ("username", "legacy-test"),
        ]);
        for path in self.store.ss.find_matching_items(&attributes)? {
            self.store.ss.delete(&path)?;
        }
        Ok(())
    }
}

#[test]
fn legacy_default_prefers_exact_target_and_preserves_other_items() -> Result<()> {
    let fixture = Fixture::new()?;
    fixture.create(&[("target", "other")], b"other-secret")?;
    fixture.create(&[("target", "default")], b"default-secret")?;
    let entry = fixture
        .store
        .build_legacy_default(&fixture.name, "legacy-test");
    assert_eq!(entry.get_secret()?, b"default-secret");

    let general = fixture
        .store
        .build(&fixture.name, "legacy-test", /*modifiers*/ None)?;
    assert!(matches!(general.get_secret(), Err(Error::Ambiguous(entries)) if entries.len() == 2));

    entry.set_secret(b"updated-default")?;
    let mut expected = vec![
        fixture.expected(&[("target", "default")], b"updated-default"),
        fixture.expected(&[("target", "other")], b"other-secret"),
    ];
    expected.sort();
    assert_eq!(fixture.snapshot()?, expected);

    entry.delete_credential()?;
    assert_eq!(
        fixture.snapshot()?,
        vec![fixture.expected(&[("target", "other")], b"other-secret")]
    );
    fixture.clear()
}

#[test]
fn legacy_default_fallback_preserves_old_attributes_and_new_target() -> Result<()> {
    let fixture = Fixture::new()?;
    fixture.create(&[], b"legacy-secret")?;
    let entry = fixture
        .store
        .build_legacy_default(&fixture.name, "legacy-test");
    assert_eq!(entry.get_secret()?, b"legacy-secret");
    entry.set_secret(b"updated-legacy")?;
    assert_eq!(
        fixture.snapshot()?,
        vec![fixture.expected(&[], b"updated-legacy")]
    );
    entry.delete_credential()?;
    assert!(matches!(entry.get_secret(), Err(Error::NoEntry)));

    // The old fallback searches by service and user in the default collection;
    // it does not require the item to have no target attribute.
    fixture.create(&[("target", "other")], b"old-target-secret")?;
    assert_eq!(entry.get_secret()?, b"old-target-secret");
    entry.set_secret(b"updated-old-target")?;
    assert_eq!(
        fixture.snapshot()?,
        vec![fixture.expected(&[("target", "other")], b"updated-old-target")]
    );
    entry.delete_credential()?;

    entry.set_secret(b"new-default")?;
    assert_eq!(
        fixture.snapshot()?,
        vec![fixture.expected(&[("target", "default")], b"new-default")]
    );
    fixture.clear()
}

#[test]
fn legacy_default_ambiguity_refuses_read_update_and_delete() -> Result<()> {
    let fixture = Fixture::new()?;
    let entry = fixture
        .store
        .build_legacy_default(&fixture.name, "legacy-test");
    for (first, second) in [("default", "default"), ("first", "second")] {
        fixture.create(&[("target", first), ("fixture", "one")], b"one")?;
        fixture.create(&[("target", second), ("fixture", "two")], b"two")?;
        let before = fixture.snapshot()?;
        assert!(matches!(entry.get_secret(), Err(Error::Ambiguous(entries)) if entries.len() == 2));
        assert!(
            matches!(entry.set_secret(b"must-not-be-written"), Err(Error::Ambiguous(entries)) if entries.len() == 2)
        );
        assert!(
            matches!(entry.delete_credential(), Err(Error::Ambiguous(entries)) if entries.len() == 2)
        );
        assert_eq!(fixture.snapshot()?, before);
        fixture.clear()?;
    }
    Ok(())
}
