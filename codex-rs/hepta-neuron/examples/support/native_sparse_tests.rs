use super::*;
use pretty_assertions::assert_eq;

#[test]
fn source_wire_refuses_target_and_hidden_role_fields() -> Result<()> {
    let value = json!({
        "schema":schema::SOURCE_SCHEMA,"task":"boundary","law":0,
        "episodes":[{"episode_id":Digest32::of_bytes(b"independent-episode").to_string(),
            "query":-1,"ticks":vec![[[0_i32;2];7];40]}]
    });
    let source: schema::Source = serde_json::from_value(value.clone())?;
    source.validate("boundary", &mut std::collections::BTreeSet::new())?;
    for field in [
        "target",
        "targets_q24",
        "hidden_roles",
        "label_path",
        "seed",
    ] {
        let mut bad = value.clone();
        bad[field] = json!(1);
        assert!(serde_json::from_value::<schema::Source>(bad).is_err());
    }
    let mut bad = value;
    bad["episodes"][0]["episode_id"] = json!("short");
    let parsed: schema::Source = serde_json::from_value(bad)?;
    assert!(
        parsed
            .validate("boundary", &mut std::collections::BTreeSet::new())
            .is_err()
    );
    Ok(())
}

#[test]
fn real_native_fit_keeps_original_q24_kernel_and_refuses_retyped_feature_domain() -> Result<()> {
    let rows = [-schema::Q, schema::Q]
        .into_iter()
        .flat_map(|x| [-schema::Q, schema::Q].map(move |y| (x, y)))
        .enumerate()
        .map(|(i, (x, y))| {
            (
                Digest32::of_bytes(format!("native-example-qualification-{i}").as_bytes())
                    .to_string(),
                [x, schema::Q, y, schema::Q],
                y,
            )
        })
        .collect::<Vec<_>>();
    let (bytes, receipt) = head::fit(
        "boundary",
        [1, 5],
        /*code*/ 3,
        /*query*/ -1,
        &rows,
        Digest32::of_bytes(b"authored-qualification-labels"),
    )?;
    assert_eq!(receipt.training_rows, 4);
    assert!(receipt.authority_deny_all);
    let learned = head::decode(
        &bytes,
        "boundary",
        [1, 5],
        /*code*/ 3,
        /*query*/ -1,
    )?;
    let prediction = head::predict(
        &learned,
        &Digest32::of_bytes(b"new-qualification-episode").to_string(),
        [schema::Q / 3, schema::Q, schema::Q / 2, schema::Q],
    )?;
    assert!((prediction - schema::Q / 2).abs() < schema::Q / 100);
    assert!(
        head::decode(
            &bytes,
            "different-task",
            [1, 5],
            /*code*/ 3,
            /*query*/ -1
        )
        .is_err()
    );
    assert!(
        head::decode(
            &bytes,
            "boundary",
            [1, 4],
            /*code*/ 3,
            /*query*/ -1
        )
        .is_err()
    );
    assert!(
        head::decode(
            &bytes,
            "boundary",
            [1, 5],
            /*code*/ 2,
            /*query*/ -1
        )
        .is_err()
    );
    assert!(
        head::decode(
            &bytes,
            "boundary",
            [1, 5],
            /*code*/ 3,
            /*query*/ 1
        )
        .is_err()
    );
    Ok(())
}
