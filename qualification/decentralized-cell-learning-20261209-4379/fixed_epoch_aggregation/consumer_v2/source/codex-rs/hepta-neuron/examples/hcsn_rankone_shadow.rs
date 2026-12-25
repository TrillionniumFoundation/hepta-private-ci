use std::error::Error;
use std::fs;
use std::io::Write;

use codex_hepta_neuron::hcsn_shadow_readout::FeatureOrigin;
use codex_hepta_neuron::hcsn_shadow_readout::HcsnShadowReadoutV1;
use codex_hepta_neuron::hcsn_shadow_readout::ObservationLaw;
use codex_hepta_neuron::hcsn_shadow_readout::ReadoutScope;
use codex_hepta_neuron::hcsn_shadow_readout::ordered_rankone_v2::HcsnOrderedRankOneReadoutV2;
use codex_hepta_neuron::hcsn_shadow_readout::ordered_rankone_v2::RankOneOriginV2;
use codex_hepta_neuron::hcsn_shadow_readout::ordered_rankone_v2::RankOneReadoutScopeV2;
use codex_hepta_neuron::hcsn_shadow_readout::ordered_rankone_v2::RecordedFeatureProfileV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Scope {
    RankOneV2 {
        artifact: String,
        contract: String,
        candidate_source: String,
        epoch: String,
        source_manifest: String,
        base_checkpoint: String,
        support: String,
        feature_source: String,
        feature_profile: String,
    },
    LegacyV1 {
        artifact: String,
        contract: String,
        graph: String,
        base_checkpoint: String,
        support: String,
        request: String,
    },
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    artifact_utf8: String,
    contract_utf8: String,
    scope: Scope,
}

fn pin(value: &str) -> Result<Digest32, Box<dyn Error>> {
    Ok(value.parse()?)
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 2 {
        return Err("usage: hcsn_rankone_shadow REQUEST OUTPUT".into());
    }
    if fs::metadata(&args[0])?.len() > 131072 {
        return Err("request exceeds 128 KiB".into());
    }
    let raw = fs::read(&args[0])?;
    let request: Request = serde_json::from_slice(&raw)?;
    let artifact = request.artifact_utf8.as_bytes();
    let contract = request.contract_utf8.as_bytes();
    let mut output = match request.scope {
        Scope::RankOneV2 {
            artifact: artifact_pin,
            contract: contract_pin,
            candidate_source,
            epoch,
            source_manifest,
            base_checkpoint,
            support,
            feature_source,
            feature_profile,
        } => {
            let profile = match feature_profile.as_str() {
                "baseline-batch-2" => RecordedFeatureProfileV2::BaselineBatchTwo,
                "reset-episodes-batch-1" => RecordedFeatureProfileV2::ResetEpisodesBatchOne,
                _ => return Err("unknown feature execution profile".into()),
            };
            let scope = RankOneReadoutScopeV2 {
                artifact: pin(&artifact_pin)?,
                contract: pin(&contract_pin)?,
                candidate_source: pin(&candidate_source)?,
                origin: RankOneOriginV2 {
                    epoch: pin(&epoch)?,
                    source_manifest: pin(&source_manifest)?,
                    base_checkpoint: pin(&base_checkpoint)?,
                    support: pin(&support)?,
                    feature_source: pin(&feature_source)?,
                    feature_profile: profile,
                },
            };
            match HcsnOrderedRankOneReadoutV2::load(artifact, contract, scope) {
                Ok(head) => {
                    let predictions = head
                        .predict_recorded(scope.origin)
                        .map_err(|error| std::io::Error::other(format!("{error:?}")))?;
                    let rows: Vec<_> = predictions
                        .iter()
                        .map(|row| {
                            json!({"row_id":row.row_id,
                        "value_bits_hex":format!("{:016x}", row.value.to_bits()),"value":row.value})
                        })
                        .collect();
                    json!({"accepted":true,"profile":"rank_one_v2","deny_all":head.authority()==AuthorityPosture::DENY_ALL,
                        "feature_profile":feature_profile,"forward_evaluations":rows.len(),"rows":rows})
                }
                Err(error) => {
                    json!({"accepted":false,"profile":"rank_one_v2","error":format!("{error:?}"),"forward_evaluations":0})
                }
            }
        }
        Scope::LegacyV1 {
            artifact: artifact_pin,
            contract: contract_pin,
            graph,
            base_checkpoint,
            support,
            request,
        } => {
            let scope = ReadoutScope {
                artifact: pin(&artifact_pin)?,
                contract: pin(&contract_pin)?,
                origin: FeatureOrigin {
                    graph: pin(&graph)?,
                    base_checkpoint: pin(&base_checkpoint)?,
                    observation_law: ObservationLaw::LegacyStepInitialActiveRisk,
                },
                support: pin(&support)?,
                request: pin(&request)?,
            };
            match HcsnShadowReadoutV1::load(artifact, contract, scope) {
                Ok(head) => {
                    json!({"accepted":true,"profile":"legacy_v1","deny_all":head.authority()==AuthorityPosture::DENY_ALL,"forward_evaluations":0})
                }
                Err(error) => {
                    json!({"accepted":false,"profile":"legacy_v1","error":format!("{error:?}"),"forward_evaluations":0})
                }
            }
        }
    };
    output["schema"] = json!("hepta.hcsn.versioned-shadow-cold-result.v2");
    output["input_sha256"] = json!(Digest32::of_bytes(&raw).to_string());
    output["artifact_sha256"] = json!(Digest32::of_bytes(artifact).to_string());
    output["contract_sha256"] = json!(Digest32::of_bytes(contract).to_string());
    output["production_adoption_claimed"] = json!(false);
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&args[1])?;
    file.write_all(&serde_json::to_vec_pretty(&output)?)?;
    file.write_all(b"\n")?;
    file.sync_all()?;
    println!("{}", serde_json::to_string(&output)?);
    Ok(())
}
