//! Synthetic numerical/codec cases; no Artifact, native training or adoption.
use super::*;
use super::super::super::continuation::{CompleteGoalErrorReadoutV2,MetadataV2,PROFILE,continue_numerical,frames};
use pretty_assertions::assert_eq;

fn source<'a>(root:&'a AuthoredGoalErrorRootV1,rows:&'a [FreshGoalErrorRowV1],label:&str) -> FitSources<'a> {
    let digest=Digest32::of_bytes(label.as_bytes());
    FitSources {root,rows,dataset:digest,native_dataset:digest,training_code:digest,
        protected_started_unix_ms:None,training_attempt_offset_nanos:0}
}

fn change_metadata(bytes:&[u8],change:impl FnOnce(&mut MetadataV2)) -> Result<Vec<u8>> {
    let parts=frames(bytes)?;let mut metadata:MetadataV2=serde_json::from_slice(parts[1])?;
    change(&mut metadata);let changed=serde_json::to_vec(&metadata)?;let mut output=PROFILE.as_bytes().to_vec();
    for part in [parts[0],changed.as_slice(),parts[2],parts[3]] {
        output.extend_from_slice(&(part.len() as u64).to_le_bytes());output.extend_from_slice(part);
    }Ok(output)
}

#[test]
fn continued_payload_keeps_complete_nonzero_ancestry_and_cold_parameters_across_two_updates() -> Result<()> {
    let (root,rows)=fixture()?;
    let plan=FreshGoalErrorFitPlanV1 {steps:3,requested_learning_rate:1.0,l2:0.01,maximum_elapsed_micros:1_000_000};
    let first=fit(source(&root,&rows,"synthetic first"),&plan,&||Ok(())).model?;
    let original=CompleteGoalErrorReadoutV2::from_original_bytes(first.payload(),first.digest())?;
    assert_eq!((original.continuation_depth(),original.parent_readout_digest()),(0,None));
    let second=continue_numerical(source(&root,&rows,"synthetic second"),&original,&plan,&||Ok(()))?;
    assert_eq!(second.progress.completed_parameter_steps,3);let second=second.model?;
    assert_eq!((second.continuation_depth(),second.parent_readout_digest()),(1,Some(original.digest())));
    assert_eq!(frames(second.payload())?[0],first.payload());
    assert!(FreshGoalErrorReadoutV1::from_original_bytes(second.payload(),second.digest()).is_err());
    let cold=CompleteGoalErrorReadoutV2::from_original_bytes(second.payload(),second.digest())?;
    let third=continue_numerical(source(&root,&rows,"synthetic third"),&cold,&plan,&||Ok(()))?.model?;
    let restored=CompleteGoalErrorReadoutV2::from_original_bytes(third.payload(),third.digest())?;
    assert_eq!((restored.continuation_depth(),restored.parent_readout_digest()),(2,Some(second.digest())));
    assert_eq!((restored.payload(),restored.root().payload()),(third.payload(),root.payload()));
    assert_eq!(frames(restored.payload())?[0],second.payload());
    let mut datasets=["synthetic first","synthetic second","synthetic third"].map(|v|Digest32::of_bytes(v.as_bytes()));
    datasets.sort();assert_eq!(restored.described_native_dataset_union(),&datasets);
    let query=vec![0.125;WIDTH];
    assert_eq!(restored.estimate_uncalibrated_goal_error(&query)?.to_bits(),third.estimate_uncalibrated_goal_error(&query)?.to_bits());
    assert_ne!(restored.estimate_uncalibrated_goal_error(&rows[1].features)?.to_bits(),original.estimate_uncalibrated_goal_error(&rows[1].features)?.to_bits());
    let metadata:MetadataV2=serde_json::from_slice(restored.metadata_bytes())?;
    assert_eq!((metadata.authority.as_str(),metadata.initialization.as_str()),("NO_ADOPTION","exact-full-parent-weights-and-bias"));
    Ok(())
}

#[test]
fn rehashed_continuation_cannot_drop_ancestor_datasets_substitute_parent_or_claim_a_different_depth() -> Result<()> {
    let (root,rows)=fixture()?;
    let plan=FreshGoalErrorFitPlanV1 {steps:2,requested_learning_rate:0.25,l2:0.01,maximum_elapsed_micros:1_000_000};
    let first=fit(source(&root,&rows,"synthetic retained ancestor"),&plan,&||Ok(())).model?;
    let parent=CompleteGoalErrorReadoutV2::from_original_bytes(first.payload(),first.digest())?;
    let child=continue_numerical(source(&root,&rows,"synthetic new dataset"),&parent,&plan,&||Ok(()))?.model?;
    let mutations=[
        change_metadata(child.payload(),|m|m.native_dataset_union=vec![m.native_dataset.clone()])?,
        change_metadata(child.payload(),|m|m.parent_readout=Digest32::of_bytes(b"other full parent").to_string())?,
        change_metadata(child.payload(),|m|m.continuation_depth=0)?,
        change_metadata(child.payload(),|m|m.initialization="authored-zero".into())?,
    ];
    for changed in mutations {assert!(CompleteGoalErrorReadoutV2::from_original_bytes(&changed,Digest32::of_bytes(&changed)).is_err());}
    let mut truncated=child.payload().to_vec();truncated.pop();
    assert!(CompleteGoalErrorReadoutV2::from_original_bytes(&truncated,Digest32::of_bytes(&truncated)).is_err());
    let mut changed=child.payload().to_vec();
    let domain=b"hepta.continued-software-goal-error-parameters.f64le.v2";
    let start=changed.windows(domain.len()).position(|v|v==domain).ok_or("full new parameter frame")?+domain.len();
    changed[start+7]=0x80;
    assert!(CompleteGoalErrorReadoutV2::from_original_bytes(&changed,Digest32::of_bytes(&changed)).is_err());
    Ok(())
}
