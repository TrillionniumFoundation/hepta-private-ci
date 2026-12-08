use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::cell_semantic_wire::identifier;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::cell_semantic_wire::require_digest;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use serde::Deserialize;
use serde::Serialize;
use std::collections::BTreeMap;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ProspectiveBehaviorOwnerContextV1 {
    pub principal_id: String,
    pub fold_id: String,
    pub window_id: String,
    pub episode_id: String,
    pub objective_id: String,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ProspectiveBehaviorPolicyV1 {
    pub policy_id: String,
    pub source_sha256: String,
    pub artifact_sha256: String,
    pub public_request_sha256: String,
    pub candidate_ids: [String; 2],
    pub action_probabilities: [f64; 2],
}

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ProspectiveBehaviorRequestV1 {
    pub schema: String,
    pub run_id: String,
    pub action_id: String,
    pub workload_episode_id: String,
    pub owner_context: ProspectiveBehaviorOwnerContextV1,
    pub policies: BTreeMap<String, ProspectiveBehaviorPolicyV1>,
}

/// An exact representational conversion, never a probability estimate or an
/// implicit rounding of an asserted behavior policy.
pub(super) fn probability(value: f64) -> SemanticPredictionResultV1<ProbabilityQ32> {
    let scaled = value * (1_u64 << 32) as f64;
    if !value.is_finite() || !(0.0..=1.0).contains(&value) || scaled.fract() != 0.0 {
        return Err("prospective probability is not exactly representable in Q32".into());
    }
    Ok(ProbabilityQ32::from_raw(scaled as u64)?)
}

impl ProspectiveBehaviorRequestV1 {
    pub(super) fn validate(
        &self,
        public: &SoftwareInferenceRequestV1,
    ) -> SemanticPredictionResultV1<()> {
        let c = &self.owner_context;
        if self.schema != "hepta.prospective-program-request.v1"
            || [
                &self.run_id,
                &self.action_id,
                &self.workload_episode_id,
                &c.principal_id,
                &c.fold_id,
                &c.window_id,
                &c.episode_id,
                &c.objective_id,
            ]
            .into_iter()
            .any(|s| !identifier(s))
            || self.policies.keys().map(String::as_str).collect::<Vec<_>>()
                != ["baseline", "candidate"]
        {
            return Err("strict predecision request and both policy distributions required".into());
        }
        let public_sha = Digest32::of_bytes(&public.canonical_bytes()?).to_string();
        let ids = public
            .candidates
            .clone()
            .map(|candidate| candidate.candidate_id);
        for p in self.policies.values() {
            if !identifier(&p.policy_id)
                || p.candidate_ids != ids
                || p.public_request_sha256 != public_sha
            {
                return Err(
                    "predecision policy differs from the original registered candidates".into(),
                );
            }
            require_digest(&p.source_sha256)?;
            require_digest(&p.artifact_sha256)?;
            let left = probability(p.action_probabilities[0])?;
            let right = probability(p.action_probabilities[1])?;
            if left.raw() + right.raw() != ProbabilityQ32::ONE.raw() {
                return Err("predecision distribution does not sum exactly to one".into());
            }
        }
        Ok(())
    }
    pub(super) fn bytes(&self) -> SemanticPredictionResultV1<Vec<u8>> {
        let bytes = canonical_policy(&serde_json::to_value(self)?)?;
        if bytes.len() > 65536 {
            return Err("bounded prospective request required".into());
        }
        Ok(bytes)
    }
}

/// Separate from the string-only perception schema. The only admitted numeric
/// leaves are exact Q32 probabilities; Python's exponent spelling is retained
/// for source hashes. No general floating-point evidence codec is introduced.
pub(super) fn canonical_policy(value: &serde_json::Value) -> SemanticPredictionResultV1<Vec<u8>> {
    fn append(value: &serde_json::Value, out: &mut Vec<u8>) -> SemanticPredictionResultV1<()> {
        match value {
            serde_json::Value::String(_) => out.extend(public_canonical_bytes(value)?),
            serde_json::Value::Array(values) => {
                out.push(b'[');
                for (i, v) in values.iter().enumerate() {
                    if i > 0 {
                        out.push(b',');
                    }
                    append(v, out)?;
                }
                out.push(b']');
            }
            serde_json::Value::Object(values) => {
                out.push(b'{');
                for (i, (k, v)) in values
                    .iter()
                    .collect::<BTreeMap<_, _>>()
                    .into_iter()
                    .enumerate()
                {
                    if i > 0 {
                        out.push(b',');
                    }
                    append(&serde_json::Value::String(k.clone()), out)?;
                    out.push(b':');
                    append(v, out)?;
                }
                out.push(b'}');
            }
            serde_json::Value::Number(number) => {
                let v = number.as_f64().ok_or("probability value")?;
                probability(v)?;
                if v == 0.0 {
                    out.extend_from_slice(b"0.0");
                    return Ok(());
                }
                let raw = serde_json::to_string(&v)?;
                let (mantissa, exponent) = match raw.split_once('e') {
                    Some((m, e)) => (m, e.parse::<i32>()?),
                    None => (raw.as_str(), 0),
                };
                let dot = mantissa.find('.').unwrap_or(mantissa.len());
                let digits = mantissa.replace('.', "");
                let first = digits
                    .find(|c| c != '0')
                    .ok_or("nonzero probability digits")?;
                let exponent = i32::try_from(dot)? - i32::try_from(first)? - 1 + exponent;
                let significant = digits[first..].trim_end_matches('0');
                let text = if exponent < -4 {
                    let tail = if significant.len() > 1 {
                        format!(".{}", &significant[1..])
                    } else {
                        String::new()
                    };
                    format!("{}{tail}e-{:02}", &significant[..1], -exponent)
                } else if exponent < 0 {
                    format!("0.{}{}", "0".repeat((-exponent - 1) as usize), significant)
                } else {
                    format!("{significant}.0")
                };
                if text.parse::<f64>()?.to_bits() != v.to_bits() {
                    return Err("exact prospective probability serialization failed".into());
                }
                out.extend_from_slice(text.as_bytes());
            }
            serde_json::Value::Null | serde_json::Value::Bool(_) => {
                return Err(
                    "prospective policy wire has only identifiers and exact probabilities".into(),
                );
            }
        }
        Ok(())
    }
    let mut out = Vec::new();
    append(value, &mut out)?;
    Ok(out)
}
