//! Read-only qualification of the seven-feature HCSN streaming ridge head.
//! The trusted host must supply its independent scope and artifact pins.
//! Feature generation, candidate adoption and effect dispatch are outside this API.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::Value;

#[cfg(feature = "hia-native")]
#[path = "hcsn_shadow_readout_native.rs"]
mod native;

/// These labels are serialized in the graph even for the legacy observation entry point.
const GRAPH_PHYSICAL_LABELS: [&str; 7] = [
    "expected_event_count",
    "marked_event_count_0",
    "marked_event_count_1",
    "first_event_probability",
    "margin",
    "occupation_rate",
    "continuation_value",
];

/// Both laws are present in the pinned source tree. The ridge producer uses the first.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ObservationLaw {
    LegacyStepInitialActiveRisk,
    PhysicalStepFullPopulationRisk,
}

/// Identity of the graph, frozen state and actual entry point which produced a row.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FeatureOrigin {
    pub graph: Digest32,
    pub base_checkpoint: Digest32,
    pub observation_law: ObservationLaw,
}

/// These hashes come from independently retained training and publication receipts.
#[derive(Clone, Copy, Debug)]
pub struct ReadoutScope {
    pub artifact: Digest32,
    pub contract: Digest32,
    pub origin: FeatureOrigin,
    pub support: Digest32,
    pub request: Digest32,
}

#[derive(Clone, Copy, Debug)]
/// Ordered outputs of BatchedFlow.step, including the immediate wall jump in first risk.
pub struct FrozenFlowRow {
    pub expected_event_count: f64,
    pub marked_event_count: [f64; 2],
    pub initial_active_first_risk: f64,
    pub margin: f64,
    pub occupation_rate: f64,
    pub continuation_value: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReadoutError {
    Size,
    Identity,
    Schema,
    Geometry,
    FrozenFlow,
    NonFinite,
    #[cfg(feature = "hia-native")]
    NativeBoundary,
}

#[derive(Debug, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Tensor {
    shape: Vec<usize>,
    bits: Vec<u64>,
}

impl Tensor {
    fn values<const N: usize>(&self, shape: &[usize]) -> Result<[f64; N], ReadoutError> {
        let bits: &[u64; N] = self
            .bits
            .as_slice()
            .try_into()
            .map_err(|_| ReadoutError::Geometry)?;
        if self.shape != shape {
            return Err(ReadoutError::Geometry);
        }
        let values = bits.map(f64::from_bits);
        if values.iter().all(|v| v.is_finite()) {
            Ok(values)
        } else {
            Err(ReadoutError::NonFinite)
        }
    }
}

#[derive(Debug, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Flow {
    #[serde(rename = "drive.bias")]
    drive_bias: Tensor,
    #[serde(rename = "drive.weight")]
    drive_weight: Tensor,
    #[serde(rename = "writer.bias")]
    writer_bias: Tensor,
    #[serde(rename = "writer.weight")]
    writer_weight: Tensor,
}

impl Flow {
    fn validate(&self) -> Result<(), ReadoutError> {
        self.drive_bias.values::<1>(&[1])?;
        self.drive_weight.values::<2>(&[1, 2])?;
        self.writer_bias.values::<2>(&[2])?;
        self.writer_weight.values::<4>(&[2, 2])?;
        Ok(())
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Head {
    bias: Tensor,
    weight: Tensor,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Artifact {
    flow: Flow,
    readout: Head,
}

fn json_digest(mut value: Value) -> Result<Digest32, ReadoutError> {
    value.sort_all_objects();
    serde_json::to_vec(&value)
        .map(|v| Digest32::of_bytes(&v))
        .map_err(|_| ReadoutError::Schema)
}

fn matches(value: &Value, pin: Digest32) -> bool {
    value.as_str().and_then(|s| s.parse::<Digest32>().ok()) == Some(pin)
}

fn exact_keys(value: &Value, keys: &[&str]) -> bool {
    value
        .as_object()
        .is_some_and(|o| o.len() == keys.len() && keys.iter().all(|k| o.contains_key(*k)))
}

fn put_id(buf: &mut Vec<u8>, value: &Value) -> Result<(), ReadoutError> {
    let id = value
        .as_str()
        .filter(|s| !s.is_empty())
        .ok_or(ReadoutError::Schema)?;
    let len = u32::try_from(id.len()).map_err(|_| ReadoutError::Size)?;
    buf.extend_from_slice(&len.to_be_bytes());
    buf.extend_from_slice(id.as_bytes());
    Ok(())
}

fn put_digest(buf: &mut Vec<u8>, value: &Value) -> Result<(), ReadoutError> {
    let pin = value
        .as_str()
        .and_then(|s| s.parse::<Digest32>().ok())
        .filter(|s| !s.is_zero())
        .ok_or(ReadoutError::Identity)?;
    buf.extend_from_slice(pin.as_array());
    Ok(())
}

/// Wire identity from the #7149 HcsnStreamingUpdatePortV1 producer.
fn request_digest(v: &Value) -> Result<Digest32, ReadoutError> {
    let scope = &v["scope"];
    let budget = &v["budget"];
    let budget_keys = [
        "maximum_dataset_bytes",
        "maximum_steps",
        "maximum_elapsed_micros",
        "maximum_working_bytes",
    ];
    if !exact_keys(
        v,
        &[
            "proposal_id",
            "scope",
            "base_bundle_digest",
            "source_frontier",
            "dataset_digest",
            "dataset_bytes",
            "credit_profile_digest",
            "trainable_mask_digest",
            "trainable_parameters",
            "from_generation",
            "candidate_generation",
            "budget",
        ],
    ) || !exact_keys(
        scope,
        &["agent_id", "cell_id", "run_id", "principal_digest"],
    ) || !exact_keys(budget, &budget_keys)
        || v["trainable_parameters"] != serde_json::json!(["readout.bias", "readout.weight"])
    {
        return Err(ReadoutError::Schema);
    }
    let mut domain = b"hepta.cell.scope.v1".to_vec();
    for field in ["agent_id", "cell_id", "run_id"] {
        put_id(&mut domain, &scope[field])?;
    }
    put_digest(&mut domain, &scope["principal_digest"])?;
    let mut encoded = b"hepta.hcsn.streaming-update-request.v1\0".to_vec();
    put_id(&mut encoded, &v["proposal_id"])?;
    encoded.extend_from_slice(Digest32::of_bytes(&domain).as_array());
    for k in [
        "base_bundle_digest",
        "source_frontier",
        "dataset_digest",
        "credit_profile_digest",
        "trainable_mask_digest",
    ] {
        put_digest(&mut encoded, &v[k])?;
    }
    for number in ["dataset_bytes", "from_generation", "candidate_generation"]
        .iter()
        .map(|k| &v[*k])
        .chain(budget_keys.iter().map(|k| &budget[*k]))
    {
        let n = number
            .as_u64()
            .filter(|n| *n > 0)
            .ok_or(ReadoutError::Schema)?;
        encoded.extend_from_slice(&n.to_be_bytes());
    }
    encoded.extend_from_slice(&2u64.to_be_bytes());
    for id in v["trainable_parameters"]
        .as_array()
        .ok_or(ReadoutError::Schema)?
    {
        put_id(&mut encoded, id)?;
    }
    Ok(Digest32::of_bytes(&encoded))
}

#[derive(Debug)]
pub struct HcsnShadowReadoutV1 {
    origin: FeatureOrigin,
    weight: [f64; 7],
    bias: f64,
}

impl HcsnShadowReadoutV1 {
    /// Load the original producer's payload against the presealed flow contract.
    pub fn load(
        artifact: &[u8],
        contract: &[u8],
        scope: ReadoutScope,
    ) -> Result<Self, ReadoutError> {
        if artifact.is_empty()
            || artifact.len() > 4096
            || contract.is_empty()
            || contract.len() > 65536
        {
            return Err(ReadoutError::Size);
        }
        if [
            scope.artifact,
            scope.contract,
            scope.origin.graph,
            scope.origin.base_checkpoint,
            scope.support,
            scope.request,
        ]
        .iter()
        .any(|p| p.is_zero())
            || Digest32::of_bytes(artifact) != scope.artifact
            || Digest32::of_bytes(contract) != scope.contract
        {
            return Err(ReadoutError::Identity);
        }
        let c: Value = serde_json::from_slice(contract).map_err(|_| ReadoutError::Schema)?;
        let graph = &c["graph"];
        let base = &c["base"];
        let origin = scope.origin;
        if !matches(&c["graph_digest"], origin.graph)
            || !matches(
                &c["binding"]["base_checkpoint_digest"],
                origin.base_checkpoint,
            )
            || !matches(&c["binding"]["request_digest"], scope.request)
            || [
                &c["support"],
                &c["request"]["dataset_digest"],
                &c["binding"]["dataset_digest"],
            ]
            .iter()
            .any(|d| !matches(d, scope.support))
            || request_digest(&c["request"])? != scope.request
            || json_digest(graph.clone())? != origin.graph
            || json_digest(serde_json::json!({"base":base,"basis":graph}))?
                != origin.base_checkpoint
        {
            return Err(ReadoutError::Identity);
        }
        let names: [String; 7] = serde_json::from_value(graph["ordered_physical_features"].clone())
            .map_err(|_| ReadoutError::Schema)?;
        let aliases: [String; 7] = serde_json::from_value(graph["ordered_features"].clone())
            .map_err(|_| ReadoutError::Schema)?;
        if origin.observation_law != ObservationLaw::LegacyStepInitialActiveRisk
            || graph["source_sha256"]["qualification/hcsn_streaming/backend.py"]
                != "da220cea8c907d041c86c001e56f4404a74d8121e089685661e7db8167735940"
            || graph["source_sha256"]["qualification/hcsn_adaptive/batched_flow.py"]
                != "6910d146a9138ae5a109285a5c68102c870a248b1f69fe93f0b55c7789348495"
            || names != GRAPH_PHYSICAL_LABELS
            || aliases
                != [
                    "event",
                    "content_0",
                    "content_1",
                    "risk",
                    "margin",
                    "occupation",
                    "call",
                ]
            || graph["dtype"] != "cpu.float64"
            || graph["config"]["input_size"] != 2
            || graph["config"]["content_size"] != 2
        {
            return Err(ReadoutError::Geometry);
        }
        let payload: Artifact =
            serde_json::from_slice(artifact).map_err(|_| ReadoutError::Schema)?;
        let reference: Flow =
            serde_json::from_value(base["flow"].clone()).map_err(|_| ReadoutError::Schema)?;
        if payload.flow != reference {
            return Err(ReadoutError::FrozenFlow);
        }
        payload.flow.validate()?;
        let head = payload.readout;
        Ok(Self {
            origin,
            weight: head.weight.values(&[1, 7])?,
            bias: head.bias.values::<1>(&[1])?[0],
        })
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Scores native FP64 legacy step features. The fourth column is the upfront wall
    /// jump plus first-event risk from the initially active part of the population.
    pub fn predict(&self, origin: FeatureOrigin, row: FrozenFlowRow) -> Result<f64, ReadoutError> {
        if origin != self.origin {
            return Err(ReadoutError::Identity);
        }
        let x = [
            row.expected_event_count,
            row.marked_event_count[0],
            row.marked_event_count[1],
            row.initial_active_first_risk,
            row.margin,
            row.occupation_rate,
            row.continuation_value,
        ];
        #[cfg(feature = "hia-native")]
        let y = native::affine(self.bias, self.weight, x)?;
        #[cfg(not(feature = "hia-native"))]
        let y = self
            .weight
            .iter()
            .zip(x)
            .fold(self.bias, |acc, (w, v)| acc + w * v);
        if y.is_finite() {
            Ok(y)
        } else {
            Err(ReadoutError::NonFinite)
        }
    }
}
