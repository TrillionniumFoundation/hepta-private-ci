use std::collections::HashMap;

use keyring_core::Error;
use keyring_core::api::CredentialStoreApi;
use secret_service::EncryptionType;
use secret_service::blocking::Collection;
use secret_service::blocking::Item;
use secret_service::blocking::SecretService;

use crate::Store;

fn specifiers() -> (String, String) {
    (
        format!("hepta-legacy-default-{:032x}", fastrand::u128(..)),
        "synthetic-user".to_owned(),
    )
}

fn seed<'a>(
    collection: &'a Collection<'a>,
    service: &str,
    user: &str,
    target: Option<&str>,
    password: &str,
) -> Item<'a> {
    let mut attributes = HashMap::from([("service", service), ("username", user)]);
    if let Some(target) = target {
        attributes.insert("target", target);
    }
    collection
        .create_item(
            "isolated legacy compatibility fixture",
            attributes,
            password.as_bytes(),
            /*replace*/ false,
            "text/plain",
        )
        .unwrap()
}

#[test]
fn legacy_default_updates_and_deletes_existing_targeted_item() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let collection = ss.get_default_collection().unwrap();
    let (service, user) = specifiers();
    let item = seed(&collection, &service, &user, Some("default"), "old value");
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert_eq!(entry.get_password().unwrap(), "old value");
    entry.set_password("updated value").unwrap();
    assert_eq!(item.get_secret().unwrap(), b"updated value");
    assert_eq!(item.get_attributes().unwrap()["target"], "default");
    entry.delete_credential().unwrap();
    assert!(item.get_secret().is_err());
    assert!(matches!(entry.get_password(), Err(Error::NoEntry)));
}

#[test]
fn legacy_default_falls_back_to_unmarked_default_item() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let collection = ss.get_default_collection().unwrap();
    let (service, user) = specifiers();
    let item = seed(
        &collection,
        &service,
        &user,
        /*target*/ None,
        "legacy value",
    );
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert_eq!(entry.get_password().unwrap(), "legacy value");
    entry.set_password("updated legacy").unwrap();
    assert_eq!(item.get_secret().unwrap(), b"updated legacy");
    assert!(!item.get_attributes().unwrap().contains_key("target"));
    entry.delete_credential().unwrap();
    assert!(item.get_secret().is_err());
    assert!(matches!(entry.get_password(), Err(Error::NoEntry)));
}

#[test]
fn legacy_default_prefers_explicit_target_to_default_fallback() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let collection = ss.get_default_collection().unwrap();
    let (service, user) = specifiers();
    let old = seed(
        &collection,
        &service,
        &user,
        /*target*/ None,
        "legacy value",
    );
    let tagged = seed(
        &collection,
        &service,
        &user,
        Some("default"),
        "tagged value",
    );
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert_eq!(entry.get_password().unwrap(), "tagged value");
    entry.delete_credential().unwrap();
    assert!(tagged.get_secret().is_err());
    assert_eq!(entry.get_password().unwrap(), "legacy value");
    assert_eq!(old.get_secret().unwrap(), b"legacy value");
    entry.delete_credential().unwrap();
}

#[test]
fn legacy_default_keeps_non_default_target_in_separate_collection() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let default = ss.get_default_collection().unwrap();
    let session = ss.get_collection_by_alias("session").unwrap();
    assert_ne!(default.collection_path, session.collection_path);
    let (service, user) = specifiers();
    let other = seed(
        &session,
        &service,
        &user,
        Some("other-target"),
        "other value",
    );
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert!(matches!(entry.get_password(), Err(Error::NoEntry)));
    entry.set_password("default value").unwrap();
    assert_eq!(entry.get_password().unwrap(), "default value");
    assert_eq!(other.get_secret().unwrap(), b"other value");
    let general = store.build(&service, &user, /*modifiers*/ None).unwrap();
    assert!(matches!(general.get_password(), Err(Error::Ambiguous(found)) if found.len() == 2));
    entry.delete_credential().unwrap();
    assert!(matches!(entry.get_password(), Err(Error::NoEntry)));
    assert_eq!(general.get_password().unwrap(), "other value");
    other.delete().unwrap();
}

#[test]
fn legacy_default_does_not_fall_back_outside_default_collection() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let default = ss.get_default_collection().unwrap();
    let session = ss.get_collection_by_alias("session").unwrap();
    assert_ne!(default.collection_path, session.collection_path);
    let (service, user) = specifiers();
    let other = seed(
        &session,
        &service,
        &user,
        /*target*/ None,
        "other legacy",
    );
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert!(matches!(entry.get_password(), Err(Error::NoEntry)));
    assert!(matches!(entry.delete_credential(), Err(Error::NoEntry)));
    let old = seed(
        &default,
        &service,
        &user,
        /*target*/ None,
        "default legacy",
    );
    assert_eq!(entry.get_password().unwrap(), "default legacy");
    entry.set_password("default update").unwrap();
    assert_eq!(old.get_secret().unwrap(), b"default update");
    assert_eq!(other.get_secret().unwrap(), b"other legacy");
    entry.delete_credential().unwrap();
    assert!(matches!(entry.get_password(), Err(Error::NoEntry)));
    other.delete().unwrap();
}

#[test]
fn legacy_default_searches_all_collections_before_fallback() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let default = ss.get_default_collection().unwrap();
    let session = ss.get_collection_by_alias("session").unwrap();
    assert_ne!(default.collection_path, session.collection_path);
    let (service, user) = specifiers();
    let old = seed(
        &default,
        &service,
        &user,
        /*target*/ None,
        "default legacy",
    );
    let moved = seed(&session, &service, &user, Some("default"), "moved default");
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert_eq!(entry.get_password().unwrap(), "moved default");
    entry.delete_credential().unwrap();
    assert!(moved.get_secret().is_err());
    assert_eq!(old.get_secret().unwrap(), b"default legacy");
    assert_eq!(entry.get_password().unwrap(), "default legacy");
    entry.delete_credential().unwrap();
}

#[test]
fn legacy_default_reports_ambiguity_without_mutating_targeted_items() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let collection = ss.get_default_collection().unwrap();
    let (service, user) = specifiers();
    let first = seed(&collection, &service, &user, Some("default"), "first value");
    let second = seed(
        &collection,
        &service,
        &user,
        Some("default"),
        "second value",
    );
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert!(matches!(entry.get_password(), Err(Error::Ambiguous(found)) if found.len() == 2));
    assert!(
        matches!(entry.set_password("must not write"), Err(Error::Ambiguous(found)) if found.len() == 2)
    );
    assert!(matches!(entry.delete_credential(), Err(Error::Ambiguous(found)) if found.len() == 2));
    assert_eq!(
        [first.get_secret().unwrap(), second.get_secret().unwrap()],
        [b"first value".to_vec(), b"second value".to_vec()],
    );
    first.delete().unwrap();
    second.delete().unwrap();
}

#[test]
fn legacy_default_reports_ambiguity_in_default_collection_fallback() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let collection = ss.get_default_collection().unwrap();
    let (service, user) = specifiers();
    let first = seed(
        &collection,
        &service,
        &user,
        /*target*/ None,
        "first value",
    );
    let second = seed(
        &collection,
        &service,
        &user,
        /*target*/ None,
        "second value",
    );
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert!(matches!(entry.get_password(), Err(Error::Ambiguous(found)) if found.len() == 2));
    assert!(
        matches!(entry.set_password("must not write"), Err(Error::Ambiguous(found)) if found.len() == 2)
    );
    assert!(matches!(entry.delete_credential(), Err(Error::Ambiguous(found)) if found.len() == 2));
    assert_eq!(
        [first.get_secret().unwrap(), second.get_secret().unwrap()],
        [b"first value".to_vec(), b"second value".to_vec()],
    );
    first.delete().unwrap();
    second.delete().unwrap();
}

#[test]
fn legacy_default_collection_fallback_retains_service_user_matching() {
    let ss = SecretService::connect(EncryptionType::Dh).unwrap();
    let collection = ss.get_default_collection().unwrap();
    let (service, user) = specifiers();
    let item = seed(
        &collection,
        &service,
        &user,
        Some("custom-target"),
        "old behavior",
    );
    let store = Store::new().unwrap();
    let entry = store.build_legacy_default(&service, &user);
    assert_eq!(entry.get_password().unwrap(), "old behavior");
    entry.set_password("updated value").unwrap();
    assert_eq!(item.get_secret().unwrap(), b"updated value");
    assert_eq!(item.get_attributes().unwrap()["target"], "custom-target");
    entry.delete_credential().unwrap();
    assert!(item.get_secret().is_err());
}
