//! Exercise the actual in-memory host writer and opaque weak observations.
//! No test manifest is installed in a ModelClient or approved for production.

use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_extension_api::HostedGenerationSelectionV1;
use codex_extension_api::HostedGenerationTokenizerIdentityV1;
use codex_extension_api::HostedModelConfigurationOwnerV1;
use codex_extension_api::HostedModelConfigurationV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use pretty_assertions::assert_eq;

fn now_ms() -> Result<u64, std::time::SystemTimeError> {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|value| {
        match u64::try_from(value.as_millis()) {
            Ok(value) => value,
            Err(error) => panic!("bounded actual wall clock: {error:?}"),
        }
    })
}

fn digest(byte: char) -> ModelProviderSha256Digest {
    match ModelProviderSha256Digest::parse(byte.to_string().repeat(64)) {
        Ok(value) => value,
        Err(error) => panic!("called `Result::unwrap()` on an `Err` value: {error:?}"),
    }
}

fn selection() -> HostedGenerationSelectionV1 {
    HostedGenerationSelectionV1 {
        provider_id: "qualified-host".to_owned(),
        model: "generation-model".to_owned(),
        purpose: ModelProviderRequestKind::Turn,
        encoding: HostedModelRequestEncodingV1::ResponsesJson,
        revision: "a".repeat(40),
        manifest_sha256: digest('1'),
        counting_profile_sha256: digest('2'),
        model_profile_sha256: digest('3'),
        tokenizer: HostedGenerationTokenizerIdentityV1 {
            provider_id: "qualified-host".to_owned(),
            model: "generation-model".to_owned(),
            tokenizer_version: "fixture-exact-v1".to_owned(),
            tokenizer_binary_sha256: digest('4'),
            vocabulary_sha256: digest('5'),
            normalization_policy_sha256: digest('6'),
            identity_sha256: digest('7'),
        },
        expires_unix_ms: match now_ms() {
            Ok(now) => match now.checked_add(60_000) {
                Some(expires) => expires,
                None => panic!("called `Option::unwrap()` on a `None` value"),
            },
            Err(error) => panic!("called `Result::unwrap()` on an `Err` value: {error:?}"),
        },
    }
}

fn configuration() -> HostedModelConfigurationV1 {
    HostedModelConfigurationV1 {
        provider_id: "qualified-host".to_owned(),
        model: "generation-model".to_owned(),
        purpose: Some(ModelProviderRequestKind::Turn),
        encoding: HostedModelRequestEncodingV1::ResponsesJson,
        model_info_sha256: digest('a'),
        instructions_sha256: digest('b'),
        tools_sha256: digest('c'),
        request_settings_sha256: digest('d'),
    }
}

#[test]
fn request_observation_never_implicitly_selects_generation_assets() {
    let owner = HostedModelConfigurationOwnerV1::default();
    assert!(owner.generation_selection().is_err());
    owner.observe(configuration()).unwrap();
    assert!(owner.generation_selection().is_err());
}

#[test]
fn explicit_selection_precedes_and_binds_the_actual_owner_configuration() {
    let owner = HostedModelConfigurationOwnerV1::default();
    let selected = owner.select_generation(selection()).unwrap();
    assert!(owner.current_observation().is_err());
    let actual = owner.observe(configuration()).unwrap();
    let bound = selected.bind_configuration(&actual).unwrap();
    bound.revalidate().unwrap();
    bound
        .configuration()
        .require_same_observation(&actual)
        .unwrap();
    bound.selection().require_same_selection(&selected).unwrap();
    assert_eq!(
        owner.generation_selection().unwrap().generation(),
        selected.generation()
    );
}

#[test]
fn equal_configuration_from_another_model_client_is_rejected() {
    let owner = HostedModelConfigurationOwnerV1::default();
    let foreign = HostedModelConfigurationOwnerV1::default();
    let selected = owner.select_generation(selection()).unwrap();
    let actual = owner.observe(configuration()).unwrap();
    let other = foreign.observe(configuration()).unwrap();
    assert_eq!(actual.incarnation(), other.incarnation());
    assert_eq!(actual.configuration(), other.configuration());
    assert!(selected.bind_configuration(&other).is_err());
    selected
        .bind_configuration(&actual)
        .unwrap()
        .revalidate()
        .unwrap();
}

#[test]
fn selecting_identical_fields_retires_the_original_generation() {
    let owner = HostedModelConfigurationOwnerV1::default();
    let spec = selection();
    let original = owner.select_generation(spec.clone()).unwrap();
    let actual = owner.observe(configuration()).unwrap();
    let bound = original.bind_configuration(&actual).unwrap();
    for _ in 0..3 {
        owner.generation_selection().unwrap().revalidate().unwrap();
    }
    let replacement = owner.select_generation(spec).unwrap();
    assert!(replacement.generation() > original.generation());
    assert!(original.revalidate().is_err());
    assert!(bound.revalidate().is_err());
    assert!(replacement.require_same_selection(&original).is_err());
    replacement
        .bind_configuration(&actual)
        .unwrap()
        .revalidate()
        .unwrap();
}

#[test]
fn retirement_and_reselection_cannot_reactivate_the_previous_observation() {
    let owner = HostedModelConfigurationOwnerV1::default();
    let spec = selection();
    let old = owner.select_generation(spec.clone()).unwrap();
    owner.retire_generation_selection().unwrap();
    assert!(owner.generation_selection().is_err());
    assert!(old.revalidate().is_err());
    let new = owner.select_generation(spec).unwrap();
    assert!(new.generation() >= old.generation() + 2);
    assert!(old.require_same_selection(&new).is_err());
    new.revalidate().unwrap();
}

#[test]
fn old_attempt_does_not_adopt_a_configuration_after_an_aba_change() {
    let owner = HostedModelConfigurationOwnerV1::default();
    let selected = owner.select_generation(selection()).unwrap();
    let spec = configuration();
    let original = owner.observe(spec.clone()).unwrap();
    let bound = selected.bind_configuration(&original).unwrap();
    let mut changed = spec.clone();
    changed.request_settings_sha256 = digest('e');
    owner.observe(changed).unwrap();
    let later = owner.observe(spec).unwrap();
    assert!(later.incarnation() > original.incarnation());
    assert!(bound.revalidate().is_err());
    selected
        .bind_configuration(&later)
        .unwrap()
        .revalidate()
        .unwrap();
}

#[test]
fn retained_selections_and_configuration_pairs_do_not_keep_the_client_alive() {
    let owner = HostedModelConfigurationOwnerV1::default();
    let selected = owner.select_generation(selection()).unwrap();
    let actual = owner.observe(configuration()).unwrap();
    let bound = selected.bind_configuration(&actual).unwrap();
    drop(owner);
    assert!(selected.revalidate().is_err());
    assert!(actual.revalidate().is_err());
    assert!(bound.revalidate().is_err());
}

#[test]
fn explicit_expiry_and_all_selected_metadata_are_required() {
    let owner = HostedModelConfigurationOwnerV1::default();
    let mut expired = selection();
    expired.expires_unix_ms = now_ms().unwrap();
    assert!(owner.select_generation(expired).is_err());
    let mutations: [fn(&mut HostedGenerationSelectionV1); 9] = [
        |row| row.manifest_sha256 = digest('0'),
        |row| row.counting_profile_sha256 = digest('0'),
        |row| row.model_profile_sha256 = digest('0'),
        |row| row.tokenizer.tokenizer_binary_sha256 = digest('0'),
        |row| row.tokenizer.vocabulary_sha256 = digest('0'),
        |row| row.tokenizer.normalization_policy_sha256 = digest('0'),
        |row| row.tokenizer.identity_sha256 = digest('0'),
        |row| row.tokenizer.model = "other".to_owned(),
        |row| row.revision = "0".repeat(40),
    ];
    for mutate in mutations {
        let mut spec = selection();
        mutate(&mut spec);
        assert!(owner.select_generation(spec).is_err());
    }
    assert!(owner.generation_selection().is_err());
}

#[test]
fn another_provider_model_purpose_or_encoding_cannot_use_the_explicit_selection() {
    let mutations: [fn(&mut HostedModelConfigurationV1); 4] = [
        |row| row.provider_id = "another-provider".to_owned(),
        |row| row.model = "another-model".to_owned(),
        |row| row.purpose = Some(ModelProviderRequestKind::Prewarm),
        |row| row.encoding = HostedModelRequestEncodingV1::ResponsesLiteJson,
    ];
    for mutate in mutations {
        let owner = HostedModelConfigurationOwnerV1::default();
        let selected = owner.select_generation(selection()).unwrap();
        let mut actual = configuration();
        mutate(&mut actual);
        let observed = owner.observe(actual).unwrap();
        assert!(selected.bind_configuration(&observed).is_err());
    }
}
