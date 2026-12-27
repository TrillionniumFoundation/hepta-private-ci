//! Bounded public-fixture input for the numerical execution comparison.
use std::collections::BTreeSet;
use std::io::Read;
use std::path::Path;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;

pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Head {
    pub cell_id: String,
    pub action_width: usize,
    pub weights_q24: Vec<i64>,
    pub bias_q24: Vec<i64>,
    pub head_digest: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Expert {
    pub expert_id: String,
    pub heads: Vec<Head>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Query {
    pub request_id: String,
    pub source_id: String,
    pub features_q24: Vec<i64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub profile: String,
    pub encoder_digest: String,
    pub generation: u64,
    pub feature_width: usize,
    pub action_ids: Vec<String>,
    pub router: Head,
    pub experts: Vec<Expert>,
    pub fixed_expert: usize,
    pub queries: Vec<Query>,
}

pub struct Model {
    pub router: CellHeadV1,
    pub experts: Vec<Vec<CellHeadV1>>,
    pub encoder: Digest32,
    pub generation: Generation,
    pub widths: Vec<usize>,
}

impl Request {
    pub fn read(path: &Path) -> Result<(Self, Vec<u8>)> {
        let mut raw = Vec::new();
        std::fs::File::open(path)?
            .take(16_777_217)
            .read_to_end(&mut raw)?;
        if raw.len() > 16_777_216 {
            return Err("input exceeds 16 MiB".into());
        }
        let request: Self = serde_json::from_slice(&raw)?;
        if request.profile != "hepta.cell-route-physical.v1"
            || !(1..=64).contains(&request.feature_width)
            || !(2..=16).contains(&request.experts.len())
            || !(1..=4096).contains(&request.queries.len())
            || request.fixed_expert >= request.experts.len()
            || request.router.action_width != request.experts.len()
        {
            return Err("invalid profile, dimensions or counts".into());
        }
        let widths: Vec<_> = request.experts[0]
            .heads
            .iter()
            .map(|head| head.action_width)
            .collect();
        if !(1..=4).contains(&widths.len())
            || request.action_ids.len() != widths.iter().sum::<usize>()
            || request.action_ids.iter().collect::<BTreeSet<_>>().len() != request.action_ids.len()
            || request.experts.iter().any(|expert| {
                expert
                    .heads
                    .iter()
                    .map(|head| head.action_width)
                    .collect::<Vec<_>>()
                    != widths
            })
        {
            return Err("action blocks or expert widths differ".into());
        }
        let mut identities = BTreeSet::new();
        for head in std::iter::once(&request.router)
            .chain(request.experts.iter().flat_map(|expert| &expert.heads))
        {
            if !identities.insert(&head.cell_id) {
                return Err("duplicate cell identity".into());
            }
        }
        if request
            .experts
            .iter()
            .map(|expert| &expert.expert_id)
            .collect::<BTreeSet<_>>()
            .len()
            != request.experts.len()
            || request
                .queries
                .iter()
                .map(|query| &query.request_id)
                .collect::<BTreeSet<_>>()
                .len()
                != request.queries.len()
            || request.queries.iter().any(|query| {
                query.features_q24.len() != request.feature_width
                    || query.source_id.is_empty()
                    || query.source_id.len() > 128
            })
        {
            return Err("duplicate identity or invalid query".into());
        }
        Ok((request, raw))
    }

    pub fn model(&self) -> Result<Model> {
        let encoder: Digest32 = self.encoder_digest.parse()?;
        let generation = Generation::new(self.generation)?;
        let build = |head: &Head| -> Result<CellHeadV1> {
            Ok(CellHeadV1::new(
                StableId::new(&head.cell_id)?,
                generation,
                encoder,
                head.head_digest.parse()?,
                self.feature_width,
                head.action_width,
                head.weights_q24.clone(),
                head.bias_q24.clone(),
                /*abstain_threshold_q24*/ 0,
            )?)
        };
        Ok(Model {
            router: build(&self.router)?,
            experts: self
                .experts
                .iter()
                .map(|expert| expert.heads.iter().map(&build).collect::<Result<Vec<_>>>())
                .collect::<Result<Vec<_>>>()?,
            encoder,
            generation,
            widths: self.experts[0]
                .heads
                .iter()
                .map(|head| head.action_width)
                .collect(),
        })
    }
}
