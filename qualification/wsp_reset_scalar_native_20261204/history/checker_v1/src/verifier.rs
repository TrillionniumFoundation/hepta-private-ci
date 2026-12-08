// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Independent rational recomputation of a fixed compact Reset qualification.
//!
//! Producer labels and bounds are checked against recomputed values. Byte/source
//! identity binds the supplied inputs; it does not authenticate a market model,
//! attest a producer execution, or authorize any parameter edit.

use crate::rational::{Band, Input, Rational as R};
use crate::schema::{BoundKind, Certificate, Contract, Envelope, Parameter, Plan};
use anyhow::{anyhow, bail, ensure, Result};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::time::{Duration, Instant};

pub(crate) const MAX_ENVELOPE_BYTES: usize = 6 * 1024 * 1024;
const MAX_CERTIFICATE_BYTES: usize = 4 * 1024 * 1024;
const MAX_PLAN_BYTES: usize = 32 * 1024;
const PROFILE: &str = "hepta.reset-linear-reward.scalar-envelope.v1";
const ORDER: i64 = 32;
const MAX_SPLITS: usize = 4096;

fn hash(bytes: &[u8]) -> String {
	Sha256::digest(bytes)
		.iter()
		.map(|x| format!("{x:02x}"))
		.collect()
}

fn valid_digest(text: &str) -> bool {
	text.len() == 64
		&& text
			.bytes()
			.all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

pub(crate) fn source_identity() -> Value {
	let files: [(&str, &[u8]); 8] = [
		("Cargo.toml", include_bytes!("../Cargo.toml")),
		("Cargo.lock", include_bytes!("../Cargo.lock")),
		("rustfmt.toml", include_bytes!("../rustfmt.toml")),
		("src/main.rs", include_bytes!("main.rs")),
		("src/rational.rs", include_bytes!("rational.rs")),
		("src/schema.rs", include_bytes!("schema.rs")),
		("src/verifier.rs", include_bytes!("verifier.rs")),
		("src/contract.json", include_bytes!("contract.json")),
	];
	let mut digest = Sha256::new();
	digest.update(b"hepta-reset-checker-named-source-v1\0");
	let mut manifest = Vec::new();
	for (name, bytes) in files {
		digest.update(name.as_bytes());
		digest.update([0]);
		digest.update((bytes.len() as u64).to_be_bytes());
		digest.update(bytes);
		manifest.push(json!({"path": name, "bytes": bytes.len(), "sha256": hash(bytes)}));
	}
	let source_hash: String = digest
		.finalize()
		.iter()
		.map(|x| format!("{x:02x}"))
		.collect();
	json!({"checker_source_sha256": source_hash, "files": manifest})
}

fn check_deadline(end: Instant) -> Result<()> {
	ensure!(
		Instant::now() < end,
		"30-second cooperative arithmetic deadline exceeded"
	);
	Ok(())
}

struct Arithmetic {
	end: Instant,
	exponentials: BTreeMap<R, Band>,
}

impl Arithmetic {
	fn new(end: Instant) -> Self {
		Self {
			end,
			exponentials: BTreeMap::new(),
		}
	}

	fn exponential(&mut self, x: &R) -> Result<Band> {
		check_deadline(self.end)?;
		ensure!(
			*x >= R::integer(0) && *x <= R::integer(3),
			"fixed exponential domain"
		);
		if let Some(band) = self.exponentials.get(x) {
			return Ok(band.clone());
		}
		let mut term = R::integer(1);
		let mut sum = term.clone();
		for k in 1..=ORDER {
			check_deadline(self.end)?;
			term = term.mul(x).div_positive(&R::integer(k))?;
			sum = sum.add(&term);
		}
		let next = term.mul(x).div_positive(&R::integer(ORDER + 1))?;
		let tail_ratio = x.div_positive(&R::integer(ORDER + 2))?;
		let upper = sum.add(&next.div_positive(&R::integer(1).sub(&tail_ratio))?);
		let band = Band {
			lo: upper.reciprocal_positive()?,
			hi: sum.reciprocal_positive()?,
		};
		self.exponentials.insert(x.clone(), band.clone());
		Ok(band)
	}

	fn numerator(x: &R) -> Result<R> {
		Ok(x.sub(&R::ratio(1, 20)?)
			.sub(&x.mul(x).div_positive(&R::integer(4))?))
	}

	fn point(&mut self, x: &R) -> Result<Band> {
		ensure!(
			*x >= R::ratio(1, 4)? && *x <= R::integer(3),
			"fixed parameter domain"
		);
		let e = self.exponential(x)?;
		let numerator = Self::numerator(x)?;
		ensure!(
			numerator > R::integer(0),
			"fixture numerator must remain positive"
		);
		Band::point(numerator).div_positive(&Band {
			lo: R::integer(1).sub(&e.hi),
			hi: R::integer(1).sub(&e.lo),
		})
	}

	fn leaf(&mut self, left: &R, right: &R) -> Result<(R, BoundKind)> {
		ensure!(
			R::ratio(1, 4)? <= *left && *left < *right && *right <= R::integer(3),
			"leaf endpoints must be strict and inside the original domain"
		);
		ensure!(
			left.bounded_dyadic_endpoint() && right.bounded_dyadic_endpoint(),
			"leaf endpoints need bounded dyadic representations (denominator at most 2^60)"
		);
		let el = self.exponential(left)?;
		let er = self.exponential(right)?;
		let e = Band {
			lo: er.lo,
			hi: el.hi,
		};
		let denominator = Band {
			lo: R::integer(1).sub(&e.hi),
			hi: R::integer(1).sub(&e.lo),
		};
		let nl = Self::numerator(left)?;
		let nr = Self::numerator(right)?;
		let mut numerator = Band {
			lo: nl.clone().min(nr.clone()),
			hi: nl.max(nr),
		};
		if *left <= R::integer(2) && R::integer(2) <= *right {
			numerator.hi = numerator.hi.max(Self::numerator(&R::integer(2))?);
		}
		let first_derivative = Band {
			lo: R::integer(1).sub(&right.div_positive(&R::integer(2))?),
			hi: R::integer(1).sub(&left.div_positive(&R::integer(2))?),
		};
		let derivative_numerator = first_derivative.mul(&denominator).sub(&numerator.mul(&e));
		if derivative_numerator.lo >= R::integer(0) {
			return Ok((self.point(right)?.hi, BoundKind::Increasing));
		}
		if derivative_numerator.hi <= R::integer(0) {
			return Ok((self.point(left)?.hi, BoundKind::Decreasing));
		}
		Ok((
			numerator.div_positive(&denominator)?.hi,
			BoundKind::Interval,
		))
	}
}

fn claimed(value: &Input, computed: &R, label: &str) -> Result<()> {
	ensure!(
		R::parse(value)? == *computed,
		"{label} differs from independent exact arithmetic"
	);
	Ok(())
}

fn claimed_band(value: &[Input; 2], computed: &Band, label: &str) -> Result<()> {
	claimed(&value[0], &computed.lo, label)?;
	claimed(&value[1], &computed.hi, label)
}

fn word(text: &str) -> Result<[u8; 4]> {
	ensure!(
		text.len() == 8
			&& text
				.bytes()
				.all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)),
		"a parameter is exactly four little-endian bytes as lowercase hex"
	);
	let mut result = [0_u8; 4];
	for (index, slot) in result.iter_mut().enumerate() {
		*slot = u8::from_str_radix(&text[index * 2..index * 2 + 2], 16)?;
	}
	Ok(result)
}

fn parameter(
	value: &Parameter,
	exact_word: &str,
	arithmetic: &mut Arithmetic,
) -> Result<(R, Band)> {
	ensure!(
		value.f32_le_hex == exact_word,
		"certificate parameter differs from supplied four bytes"
	);
	let bytes = word(exact_word)?;
	ensure!(
		valid_digest(&value.sha256) && hash(&bytes) == value.sha256,
		"parameter word digest mismatch"
	);
	let r = R::from_positive_f32_bytes(bytes)?;
	claimed(&value.r, &r, "serialized F32 rational")?;
	let band = arithmetic.point(&r)?;
	claimed_band(&value.objective_band, &band, "parameter objective band")?;
	Ok((r, band))
}

fn validate_plan(plan: &Plan, envelope: &Envelope, contract: &Contract) -> Result<()> {
	ensure!(
		plan.schema == "hepta-reset-scalar-global-gap-plan-v1" && plan.profile == PROFILE,
		"unsupported fixed Reset plan/profile"
	);
	ensure!(
		plan.contract == *contract,
		"plan changes the fixed physical, reward, fee or belief contract"
	);
	claimed(&plan.epsilon, &R::ratio(1, 100_000_000)?, "plan gap target")?;
	ensure!(
		plan.taylor_order == ORDER as u32
			&& plan.maximum_splits == MAX_SPLITS
			&& plan.work_seconds == 30
			&& plan.external_hard_seconds == 60
			&& plan.cpu_quota_percent == 100
			&& plan.memory_max_bytes == 536_870_912
			&& plan.output_bytes == MAX_CERTIFICATE_BYTES,
		"fixed plan resource/order contract changed"
	);
	ensure!(
		!plan.created_utc.is_empty()
			&& plan.created_utc.len() <= 64
			&& !plan.scope.is_empty()
			&& plan.scope.len() <= 1024,
		"bounded prospective plan metadata required"
	);
	ensure!(
		plan.prior_renewal_work_reused_not_claimed_new
			&& !plan.actual_model_or_market_experiment
			&& plan.no_test_or_validation_labels_used
			&& plan.new_model_forward == 0
			&& plan.new_backward == 0
			&& plan.gradient_steps == 0,
		"qualification-only plan scope required"
	);
	ensure!(
		plan.sources.len() == 2 && envelope.source_files.len() == 2,
		"exactly the two frozen producer/theorem sources are required"
	);
	let expected: BTreeSet<&str> = ["generate.py", "THEOREM.md"].into_iter().collect();
	let mut seen = BTreeSet::new();
	for pin in &plan.sources {
		ensure!(
			expected.contains(pin.path.as_str())
				&& seen.insert(pin.path.as_str())
				&& pin.bytes <= 64 * 1024
				&& valid_digest(&pin.sha256),
			"unique bounded source pins required"
		);
		let matching: Vec<_> = envelope
			.source_files
			.iter()
			.filter(|x| x.path == pin.path)
			.collect();
		ensure!(
			matching.len() == 1,
			"missing or duplicate frozen source content"
		);
		let actual = matching[0].utf8_contents.as_bytes();
		ensure!(
			actual.len() == pin.bytes && hash(actual) == pin.sha256,
			"source bytes differ from prospective plan"
		);
	}
	Ok(())
}

pub(crate) fn verify_json(input: &str) -> Result<String> {
	let end = Instant::now() + Duration::from_secs(30);
	ensure!(
		!input.is_empty() && input.len() <= MAX_ENVELOPE_BYTES,
		"bounded nonempty input envelope required"
	);
	let envelope: Envelope = serde_json::from_str(input)?;
	ensure!(
		!envelope.plan_json.is_empty()
			&& envelope.plan_json.len() <= MAX_PLAN_BYTES
			&& !envelope.certificate_json.is_empty()
			&& envelope.certificate_json.len() <= MAX_CERTIFICATE_BYTES,
		"plan/certificate byte limits exceeded"
	);
	let identity = source_identity();
	ensure!(
		valid_digest(&envelope.expected_checker_source_sha256)
			&& identity["checker_source_sha256"] == envelope.expected_checker_source_sha256,
		"selected checker source identity differs"
	);
	ensure!(
		valid_digest(&envelope.expected_plan_sha256)
			&& hash(envelope.plan_json.as_bytes()) == envelope.expected_plan_sha256,
		"prospective plan byte digest differs"
	);
	ensure!(
		valid_digest(&envelope.expected_certificate_sha256)
			&& hash(envelope.certificate_json.as_bytes()) == envelope.expected_certificate_sha256,
		"certificate byte digest differs"
	);
	let plan: Plan = serde_json::from_str(&envelope.plan_json)?;
	let certificate: Certificate = serde_json::from_str(&envelope.certificate_json)?;
	let contract: Contract = serde_json::from_str(include_str!("contract.json"))?;
	validate_plan(&plan, &envelope, &contract)?;
	ensure!(
		certificate.schema == "hepta.reset-scalar-global-gap.certificate.v1"
			&& certificate.profile == PROFILE
			&& certificate.contract == contract,
		"unsupported certificate profile or altered physical/reward/belief contract"
	);
	ensure!(
		certificate.plan_sha256 == envelope.expected_plan_sha256 && certificate.sources_unchanged,
		"certificate is not bound to the declared source plan"
	);
	ensure!(
		certificate.taylor_order == ORDER as u32,
		"fixed Taylor order changed"
	);
	let low = R::ratio(1, 4)?;
	let high = R::integer(3);
	let epsilon = R::ratio(1, 100_000_000)?;
	claimed(&certificate.domain[0], &low, "domain lower endpoint")?;
	claimed(&certificate.domain[1], &high, "domain upper endpoint")?;
	claimed(&certificate.epsilon, &epsilon, "fixed global gap target")?;
	ensure!(
		!certificate.leaves.is_empty() && certificate.leaves.len() <= MAX_SPLITS + 1,
		"leaf count exceeds fixed bound"
	);
	let stats = &certificate.statistics;
	ensure!(
		stats.partition_splits <= MAX_SPLITS
			&& stats.leaves == certificate.leaves.len()
			&& stats.partition_splits + 1 == stats.leaves
			&& (1..=stats.partition_splits + 4).contains(&stats.distinct_f32_candidates)
			&& stats.wall_seconds_before_publication.is_finite()
			&& stats.wall_seconds_before_publication >= 0.0
			&& stats.cpu_seconds_before_publication.is_finite()
			&& stats.cpu_seconds_before_publication >= 0.0,
		"invalid or inconsistent diagnostic statistics (runtime itself is not attested)"
	);
	let mut arithmetic = Arithmetic::new(end);
	let (candidate, candidate_band) = parameter(
		&certificate.candidate,
		&envelope.candidate_f32_le_hex,
		&mut arithmetic,
	)?;
	let (baseline, baseline_band) = parameter(
		&certificate.baseline,
		&envelope.baseline_f32_le_hex,
		&mut arithmetic,
	)?;
	ensure!(baseline == R::ratio(1, 2)?, "unedited baseline changed");
	let mut next_left = low;
	let mut global_upper: Option<R> = None;
	let mut kinds = [0_usize; 3];
	for leaf in &certificate.leaves {
		check_deadline(end)?;
		let left = R::parse(&leaf.left)?;
		let right = R::parse(&leaf.right)?;
		ensure!(
			left == next_left,
			"partition has a gap, overlap, wrong order or missing original endpoint"
		);
		let (upper, kind) = arithmetic.leaf(&left, &right)?;
		ensure!(
			leaf.bound_kind == kind,
			"producer derivative label is not independently established"
		);
		claimed(&leaf.upper, &upper, "leaf objective upper bound")?;
		ensure!(
			upper <= candidate_band.lo.add(&epsilon),
			"leaf fails the requested global gap"
		);
		global_upper = Some(match global_upper {
			Some(old) => old.max(upper),
			None => upper,
		});
		kinds[match kind {
			BoundKind::Increasing => 0,
			BoundKind::Decreasing => 1,
			BoundKind::Interval => 2,
		}] += 1;
		next_left = right;
	}
	ensure!(
		next_left == high,
		"partition does not cover the final original endpoint"
	);
	let global_upper = global_upper.ok_or_else(|| anyhow!("empty global enclosure"))?;
	let gap = global_upper.sub(&candidate_band.lo);
	ensure!(
		gap >= R::integer(0) && gap <= epsilon,
		"global gap is not established"
	);
	claimed(
		&certificate.global_upper,
		&global_upper,
		"global objective upper",
	)?;
	claimed(&certificate.global_gap_upper, &gap, "global gap upper")?;
	let improvement = candidate_band.sub(&baseline_band);
	ensure!(
		improvement.lo > R::integer(0),
		"strict improvement over the unedited baseline is not proved"
	);
	let first = arithmetic.exponential(&R::ratio(1, 4)?)?;
	let second = arithmetic.exponential(&R::ratio(3, 4)?)?;
	let belief = Band {
		lo: first.lo.add(&second.lo).div_positive(&R::integer(2))?,
		hi: first.hi.add(&second.hi).div_positive(&R::integer(2))?,
	};
	claimed_band(
		&certificate.belief_h_band,
		&belief,
		"initial belief Laplace mass",
	)?;
	let gross = belief.mul(&improvement);
	claimed_band(
		&certificate.gross_value_gain_band,
		&gross,
		"belief gross value gain",
	)?;
	let fee = R::ratio(1, 100)?;
	claimed(
		&certificate.assumed_edit_fee,
		&fee,
		"declared one-time edit fee",
	)?;
	let net = gross.sub(&Band::point(fee));
	claimed_band(
		&certificate.fixture_net_gain_band,
		&net,
		"fixture net value gain",
	)?;
	ensure!(
		net.lo > R::integer(0),
		"no-edit comparison fails after the declared fee"
	);
	ensure!(
		certificate.all_state_gross_improvement
			&& !certificate.all_unbounded_states_net_improvement_with_positive_fee
			&& certificate.fixture_cost_units == "declared_unitless_utility_not_measured_USD"
			&& !certificate.production_cost_priced
			&& !certificate.production_adoption_eligible
			&& !certificate.source_semantics_authenticated_by_this_arithmetic
			&& certificate.model_forward == 0
			&& certificate.backward == 0
			&& certificate.gradient_steps == 0,
		"scope claims exceed the fixed qualification"
	);
	check_deadline(end)?;
	let result = json!({
		"schema": "hepta.reset-scalar-global-gap.check.v1", "profile": PROFILE,
		"status": "exact_fixed_contract_global_gap_verified",
		"plan_sha256": envelope.expected_plan_sha256,
		"certificate_sha256": envelope.expected_certificate_sha256,
		"checker_source_sha256": envelope.expected_checker_source_sha256,
		"candidate_r": candidate.encoded(), "candidate_f32_le_hex": envelope.candidate_f32_le_hex,
		"baseline_r": baseline.encoded(), "baseline_f32_le_hex": envelope.baseline_f32_le_hex,
		"candidate_K_band": candidate_band.encoded(), "baseline_K_band": baseline_band.encoded(),
		"global_K_upper": global_upper.encoded(), "global_gap_upper": gap.encoded(),
		"epsilon": epsilon.encoded(), "belief_h_band": belief.encoded(),
		"gross_value_gain_band": gross.encoded(), "fixture_net_gain_band": net.encoded(),
		"leaf_count": certificate.leaves.len(),
		"recomputed_leaf_kinds": {"increasing": kinds[0], "decreasing": kinds[1], "interval": kinds[2]},
		"complete_original_domain_coverage": true,
		"acceptance_arithmetic": "exact reduced integer fractions; F32 decoded as bits; N=32 positive Taylor tail",
		"source_bytes_bound_to_plan": true, "source_execution_attested": false,
		"actual_market_or_model_semantics_authenticated": false,
		"all_finite_states_gross_improvement_conditional_on_declared_law": true,
		"all_unbounded_states_net_improvement_with_positive_fee": false,
		"effect_authority": false, "production_admission": false,
		"actual_model_forward_or_training": false, "live_parameters_modified": false,
		"numerical_stochastic_kernel_implementation_qualified": false,
		"scope": "Uniform global objective-gap certificate for the one declared compact scalar Reset family at an exact serialized F32 value; fixture utility and assumed fee only."
	});
	let encoded = serde_json::to_string(&result)?;
	if encoded.len() > 128 * 1024 {
		bail!("bounded result output exceeded");
	}
	Ok(encoded)
}

#[cfg(test)]
#[path = "verifier_tests.rs"]
mod tests;
