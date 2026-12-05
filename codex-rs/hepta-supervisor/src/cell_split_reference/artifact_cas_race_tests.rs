#[test]
fn cas_install_preserves_a_racing_same_bytes_object_and_cleans_staging_once() {
    let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let bytes = b"candidate-artifact";
    let plan = plan(bytes);
    let cas = FileCellSplitArtifactCasV1::open(directory.path().join("cas"))
        .unwrap_or_else(|error| panic!("cas: {error:?}"));
    let path = cas.root.join(plan.artifact_digest.to_string());
    let temporary = cas.root.join(format!(
        ".{}.{}.tmp",
        plan.artifact_digest, plan.operation_id
    ));
    // Enter the exact helper branch reached when another publisher creates
    // the final digest name after put's initial absence check. No timing or
    // thread scheduling is needed to exercise hard_link AlreadyExists.
    fs::write(&path, bytes).unwrap_or_else(|error| panic!("racing object: {error}"));
    let installed = cas.install_new_artifact(&path, &temporary, bytes, &plan);
    assert!(
        installed.is_ok(),
        "same-byte object readback must succeed after one staging cleanup: {installed:?}"
    );
    assert_eq!(
        cas.get(&plan)
            .unwrap_or_else(|error| panic!("preserved object: {error:?}")),
        bytes.to_vec()
    );
    assert!(!temporary.exists());
}
