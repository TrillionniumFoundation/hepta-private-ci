use super::*;

#[test]
fn original_number_bytes_and_duplicate_fields_are_not_normalized() -> Result<()> {
    let original = br#"{"score":0.08414094102138371,"unknown":null}"#;
    let raw = RawObject::parse(original)?;
    assert_eq!(raw.raw("score")?, "0.08414094102138371");
    raw.require_literal("unknown", "null")?;
    assert!(RawObject::parse(br#"{"score":0.1,"score":0.2}"#).is_err());
    assert!(raw.require_literal("unknown", "0.0").is_err());
    Ok(())
}

#[test]
#[ignore = "reads the exact eight original cold-process artifacts; no processes, forecasts or fits"]
fn read_original_cold_artifacts_and_rehashed_mutants() -> Result<()> {
    let root = std::path::PathBuf::from(std::env::var("HEPTA_MEMORY_ARTIFACT_ORIGINALS")?);
    let checkpoint = std::fs::read(root.join("CHECKPOINT.json"))?;
    let checkpoint_sha =
        "53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99".parse()?;
    let modes = [
        (
            "identity",
            "5eba47f97ed253c489d9753c1467f11ea81107fcb516138ea274289183fc5d11",
            "df5370f7e6c24950e7efd7acb9e7345099257bc70e657c79cc3a0491812b8c8a",
        ),
        (
            "alpha",
            "09384914036dc0e2e8cad9f600ecf924ca4947ab5905b7c99c87c20833a3a537",
            "c6faeb498dabc13f0162309c5fe1d3591ca8de9999cf76f50d759acf9522d795",
        ),
    ];
    let mut accepted = 0;
    let mut denied = 0;
    for process in 0..8 {
        for (mode, policy_sha, domain_sha) in modes {
            let dir = root.join(format!("service-{process}"));
            let policy = std::fs::read(dir.join(format!("POLICY-{mode}.json")))?;
            let domain = std::fs::read(dir.join(format!("DOMAIN-{mode}.json")))?;
            let pins = SourceMemoryArtifactPinsV1 {
                policy: policy_sha.parse()?,
                domain: domain_sha.parse()?,
                checkpoint: checkpoint_sha,
            };
            let parsed =
                SourceMemoryArtifactV1::from_original_bytes(&policy, &domain, &checkpoint, pins)?;
            assert_eq!(
                (
                    parsed.mode(),
                    parsed.pins(),
                    parsed.policy_bytes(),
                    parsed.domain_bytes()
                ),
                (mode, pins, policy.as_slice(), domain.as_slice())
            );
            assert_eq!(
                parsed.source_digest().to_string(),
                "00c1e07669ffc8ef2c546a27f111ca4843e570ffdbfb9d84bd868d51b2e922fd"
            );
            assert_eq!(
                parsed.runtime_digest().to_string(),
                "195a55f42630c1def0388aeff111af77b4302dcb7fcd9378f503d332240bb08e"
            );
            accepted += 1;
            let text = std::str::from_utf8(&policy)?;
            for (before, after) in [
                (
                    "\"native_qualification\":false",
                    "\"native_qualification\":true",
                ),
                ("\"qualified_risk\":null", "\"qualified_risk\":0.0"),
                ("\"slope\":3.001803306956002", "\"slope\":3.001803306956003"),
                (
                    "\"retained_original_training_programs\":60",
                    "\"retained_original_training_programs\":59",
                ),
                (
                    "\"learning_provenance\":\"DatasetDerived\"",
                    "\"learning_provenance\":\"BaseModel\"",
                ),
            ] {
                let mutant = text.replacen(before, after, 1);
                assert_ne!(mutant.as_bytes(), policy);
                let changed = SourceMemoryArtifactPinsV1 {
                    policy: Digest32::of_bytes(mutant.as_bytes()),
                    ..pins
                };
                assert!(
                    SourceMemoryArtifactV1::from_original_bytes(
                        mutant.as_bytes(),
                        &domain,
                        &checkpoint,
                        changed
                    )
                    .is_err()
                );
                denied += 1;
            }
            let wrong_domain = domain.iter().copied().chain([b' ']).collect::<Vec<_>>();
            let changed = SourceMemoryArtifactPinsV1 {
                domain: Digest32::of_bytes(&wrong_domain),
                ..pins
            };
            assert!(
                SourceMemoryArtifactV1::from_original_bytes(
                    &policy,
                    &wrong_domain,
                    &checkpoint,
                    changed
                )
                .is_err()
            );
            denied += 1;
        }
    }
    assert_eq!((accepted, denied), (16, 96));
    println!(
        "original_artifacts=16 rejected_rehashed_mutants=96 new_forecasts=0 new_programs=0 new_fits=0 rights=DENY_ALL"
    );
    Ok(())
}
