use crate::qualification_cases::{run_fixed, Qualification, METHODS};

#[test]
fn reuses_the_complete_qualified_eight_method_suite() {
	let mut qualification = Qualification {
		completed_methods: 0,
		verifier_calls: 0,
		accepted_calls: 0,
		rejected_calls: 0,
		trace: Vec::new(),
	};
	let outcome = run_fixed(&mut qualification);
	let trace = qualification.trace.join("\n\n");
	assert!(trace.len() <= 4 * 1024 * 1024, "fixed qualification trace cap");
	println!("BEGIN_ORIGINAL_FIXED_NDU_TRACE\n{trace}\nEND_ORIGINAL_FIXED_NDU_TRACE");
	assert!(outcome.is_ok(), "fixed qualification failed: {outcome:?}");
	assert_eq!(METHODS.len(), 8);
	assert_eq!(qualification.completed_methods, 8);
	assert_eq!(qualification.verifier_calls, 25);
	assert_eq!(qualification.accepted_calls, 11);
	assert_eq!(qualification.rejected_calls, 14);
	println!("NDU_PATHCRATE_FIXED_COUNTS methods=8 verifier_calls=25 well_formed=11 rejected=14");
}
