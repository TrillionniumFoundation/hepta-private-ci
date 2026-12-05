use super::ChainSourceSet;

#[test]
fn delivery_selector_preserves_its_original_exact_pin() -> std::io::Result<()> {
    ChainSourceSet::Delivery.require_source("376676974c537064b65b5507cbee2e2c7de00c91")?;
    for source in [
        "4fd3705d86bd8a7b44cd87917e07df5b7b854130",
        "642b8d88e0b6b84e7f6a52352d5040f9dbc6f4bd",
        "df717d7fb21a368cb5b4a240ef6221eaba977bc9",
        "45fbc027cd3d6e89a2792dca73e36a70eae42cfd",
    ] {
        assert!(ChainSourceSet::Delivery.require_source(source).is_err());
        ChainSourceSet::ContextEnvironment.require_source(source)?;
    }
    Ok(())
}

#[test]
fn context_environment_selector_rejects_delivery_and_unreviewed_pins() {
    for source in [
        "376676974c537064b65b5507cbee2e2c7de00c91",
        "0000000000000000000000000000000000000000",
        "4fd3705d86bd8a7b44cd87917e07df5b7b854131",
        "main",
        "",
    ] {
        assert!(
            ChainSourceSet::ContextEnvironment
                .require_source(source)
                .is_err()
        );
    }
}

#[test]
fn source_pins_are_not_normalized_or_accepted_as_prefixes() {
    for source in [
        "4fd3705d86bd8a7b44cd87917e07df5b7b854130\n",
        " 4fd3705d86bd8a7b44cd87917e07df5b7b854130",
        "4FD3705D86BD8A7B44CD87917E07DF5B7B854130",
        "4fd3705",
    ] {
        assert!(
            ChainSourceSet::ContextEnvironment
                .require_source(source)
                .is_err()
        );
        assert!(ChainSourceSet::Delivery.require_source(source).is_err());
    }
}
