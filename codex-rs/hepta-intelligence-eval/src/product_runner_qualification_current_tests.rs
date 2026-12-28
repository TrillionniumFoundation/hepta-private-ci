//! Complete current cohort ownership remains part of the retained source.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn current_cohort_fields_cannot_be_rebound_during_qualification_readback() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-current-cohort")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    let first = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut publication,
        request.request(50),
    )?;
    for field in 0..2 {
        let mut product = case.frozen.clone();
        match field {
            0 => product.final_cohort_digest = digest("changed-current-cohort"),
            _ => product.cohort_receipt_seal = digest("changed-current-cohort-receipt"),
        }
        let before = publication_case.snapshot(&case, &evaluation)?;
        assert!(
            runner
                .read_retained_qualification_v1(
                    &mut ProductQualificationSourceV1 {
                        product_plan: &product,
                        candidate_plan: &case.fixture.candidate_plan,
                        baseline_plan: &case.fixture.baseline_plan,
                        retained_evaluation: &mut evaluation,
                    },
                    &mut publication,
                )
                .is_err()
        );
        assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
        assert_history(
            &published(publication_case.read(
                &case,
                &mut runner,
                &mut evaluation,
                &mut publication,
            )?),
            &first,
        );
        assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    }
    Ok(())
}
