use super::*;
use crate::SourceMemoryArtifactPinsV1;
use std::path::PathBuf;

fn decode_original(index: usize, response: &[u8]) -> Result<SourceMemoryObservationV1> {
    let old = PathBuf::from(std::env::var("HEPTA_MEMORY_ARTIFACT_ORIGINALS")?);
    let dir = PathBuf::from(std::env::var("HEPTA_MEMORY_QUERY_ORIGINALS")?)
        .join(format!("service-{index}"));
    let query = dir.join("requests/0001");
    let checkpoint = std::fs::read(old.join("CHECKPOINT.json"))?;
    let plan = std::fs::read(dir.join("PLAN.json"))?;
    let request = std::fs::read(query.join("REQUEST.json"))?;
    let attempt = std::fs::read(query.join("ATTEMPT.json"))?;
    let mut artifacts = Vec::new();
    for mode in ["identity", "alpha"] {
        let policy = std::fs::read(old.join(format!("service-{index}/POLICY-{mode}.json")))?;
        let domain = std::fs::read(old.join(format!("service-{index}/DOMAIN-{mode}.json")))?;
        let pins = SourceMemoryArtifactPinsV1 {
            policy: Digest32::of_bytes(&policy),
            domain: Digest32::of_bytes(&domain),
            checkpoint: Digest32::of_bytes(&checkpoint),
        };
        artifacts.push(SourceMemoryArtifactV1::from_original_bytes(
            &policy,
            &domain,
            &checkpoint,
            pins,
        )?);
    }
    let attempts = (1..=4)
        .map(|i| std::fs::read(query.join(format!("EVAL-{i:04}-ATTEMPT.json"))))
        .collect::<std::io::Result<Vec<_>>>()?;
    let results = (1..=4)
        .map(|i| std::fs::read(query.join(format!("EVAL-{i:04}-RESULT.json"))))
        .collect::<std::io::Result<Vec<_>>>()?;
    let process = RawObject::parse(&std::fs::read(
        dir.parent()
            .ok_or("parent missing")?
            .join(format!("PROCESS-{index}.json")),
    )?)?;
    SourceMemoryObservationV1::from_completed(
        serde_json::from_slice(&request)?,
        artifacts.try_into().map_err(|_| "two artifacts")?,
        MemoryOriginalQueryV1 {
            request: &request,
            plan: &plan,
            response,
            attempt: &attempt,
            evaluation_attempts: std::array::from_fn(|i| attempts[i].as_slice()),
            evaluation_results: std::array::from_fn(|i| results[i].as_slice()),
            process_elapsed_nanos: u128::from(process.count("wall_ns")?),
        },
    )
}

#[test]
#[ignore = "reads eight original queries and their 32 original forecasts; never invokes Python or a candidate"]
fn original_queries_keep_unknown_risk_and_actual_policy_distribution() -> Result<()> {
    let root = PathBuf::from(std::env::var("HEPTA_MEMORY_QUERY_ORIGINALS")?);
    let expected = [
        [None, None],
        [Some(0.08414094102138371); 2],
        [Some(0.8549561130525906); 2],
        [None, Some(0.08414094102138371)],
    ];
    for index in 0..8 {
        let body =
            std::fs::read(root.join(format!("service-{index}/requests/0001/OBSERVATION.json")))?;
        let result = decode_original(index, &body)?;
        assert_eq!(result.development_risks(), expected[index / 2]);
        assert_eq!(
            (result.cost().count_memory_returns, result.policies().len()),
            (4, 2)
        );
    }
    let body = std::fs::read_to_string(root.join("service-0/requests/0001/OBSERVATION.json"))?;
    let (old_action, new_action) = if body.contains("\"action_probabilities\":[1.0,0.0]") {
        (
            "\"action_probabilities\":[1.0,0.0]",
            "\"action_probabilities\":[0.0,1.0]",
        )
    } else {
        (
            "\"action_probabilities\":[0.0,1.0]",
            "\"action_probabilities\":[1.0,0.0]",
        )
    };
    for (from, to) in [
        ("\"selected_risk\":null", "\"selected_risk\":0.0"),
        ("\"count_memory_returns\":4", "\"count_memory_returns\":3"),
        (old_action, new_action),
    ] {
        let mutant = body.replacen(from, to, 1);
        assert_ne!(mutant, body);
        let raw = RawObject::parse(mutant.as_bytes())?;
        let mutant = mutant.replacen(
            &raw.digest("observation_sha256")?.to_string(),
            &raw.hash_without("observation_sha256")?.to_string(),
            1,
        );
        assert!(decode_original(/*index*/ 0, mutant.as_bytes()).is_err());
    }
    println!(
        "original_queries=8 original_forecasts=32 rehashed_refusals=3 new_queries=0 new_programs=0 new_fits=0 rights=DENY_ALL"
    );
    Ok(())
}
