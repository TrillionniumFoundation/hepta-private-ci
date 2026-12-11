//! Compile-time integration contract: the native library exposes all four typed APIs.
//! No verifier call, law construction, model forward or policy calculation occurs.
use hepta_weight_program_native::ndu_q32::certificate as ndu;

#[test]
fn public_reexport_keeps_the_four_distinct_typed_profiles() {
	let _: fn(&ndu::DagReference, &ndu::ProposalBinding, Option<&ndu::DagPolicyValues>)
		-> ndu::Verification<ndu::DagReport> = ndu::verify_and_compile_dag;
	let _: fn(&ndu::RatioReference, &ndu::ProposalBinding)
		-> ndu::Verification<ndu::RatioReport> = ndu::verify_ratios;
	let _: fn(&ndu::TransientReference, &ndu::TransientProposal)
		-> ndu::Verification<ndu::TransientReport> = ndu::verify_and_compile_transient;
	let _: fn(&ndu::RateReference, &ndu::RateProposal)
		-> ndu::Verification<ndu::RateReport> = ndu::verify_and_compile_rate;
}
