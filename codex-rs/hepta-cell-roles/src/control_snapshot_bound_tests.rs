use super::*;
use pretty_assertions::assert_eq;

struct TestDirectory(PathBuf);

impl Drop for TestDirectory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn active_generation_limit_reopens_and_overflow_preserves_snapshot() {
    let root = TestDirectory(control_test_directory_at(
        "hepta-control-count-bound",
        /*tick*/ 0,
    ));
    let path = root.0.join("control");
    let mut owner = DurableControlRoleOwnerV1::open(&path).expect("open");
    let generation = Generation::new(/*value*/ 1).expect("generation");
    let fence = Digest32::of_bytes(b"count-bound-fence");
    owner
        .apply_mutation(|candidate| {
            for index in 0..DURABLE_CONTROL_MAX_RECORDS_V1 {
                candidate.activate_generation(
                    StableId::new(format!("cell.boundary.{index}")).expect("id"),
                    generation,
                    fence,
                )?;
            }
            Ok(())
        })
        .expect("persist exact supported count");
    let before = fs::read(&path).expect("read supported snapshot");
    let expected = owner.inner().clone();
    assert_eq!(
        expected.active_generations.len(),
        DURABLE_CONTROL_MAX_RECORDS_V1
    );
    assert_eq!(decode_durable_control(&before), Ok(expected.clone()));

    assert_eq!(
        owner.activate_generation(
            StableId::new("cell.boundary.overflow").expect("id"),
            generation,
            fence,
        ),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    );
    assert_eq!(owner.inner(), &expected);
    assert_eq!(fs::read(&path).expect("read after refusal"), before);
    assert_eq!(
        DurableControlRoleOwnerV1::open(&path)
            .expect("reopen after refusal")
            .inner(),
        &expected
    );
}
