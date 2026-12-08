//! Pure exact-byte layout checks on existing originals. No current history,
//! grant, owner capability, tool call or learned Artifact is fabricated.
use super::*;
use crate::PolicyEligibleToolExposureV2;
use pretty_assertions::assert_eq;

fn fixture() -> Result<(Value,Vec<PolicyEligibleToolExposureV2>,BTreeSet<Vec<String>>)> {
    let prior:Value=serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_state_process/artifact-worker-02.json"))?;
    let prior=codec::artifact(&codec::canonical_line(&prior)?,&prior["identity"],codec::STATE)?;
    let mut bodies=codec::array(&prior["checkpoint"]["sources"],256)?.iter().map(|raw| {
        let raw=codec::text(raw)?.as_bytes();PolicyEligibleToolExposureV2::from_original_bytes(raw,Digest32::of_bytes(raw))
    }).collect::<Result<Vec<_>>>()?;
    let extra:Value=serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_exposure_v2/next-task-public-originals-v1.json"))?;
    for row in codec::array(&extra["entries"],5)? {
        let raw=codec::text(&row["body_utf8"])?.as_bytes();bodies.push(PolicyEligibleToolExposureV2::from_original_bytes(raw,codec::text(&row["body_sha256"])?.parse()?)?);
    }
    let old=codec::source_map(&prior["checkpoint"]["sources"])?;
    let mut windows=codec::windows(&prior["checkpoint"]["stage_windows"],&old)?;
    windows.insert(bodies[14..17].iter().map(|body|body.digest().to_string()).collect());
    Ok((prior,bodies,windows))
}

#[test]
fn exact_original_prefix_and_new_suffix_preserve_window_identity_without_repacking_old_grants() -> Result<()> {
    let (prior,bodies,windows)=fixture()?;
    let (old,batches)=delta_layout(&prior,&bodies,&windows,14,&[5],1)?;
    assert_eq!(old.len(),2);assert_eq!(batches.len(),1);assert_eq!(batches[0].bodies().len(),5);
    assert_eq!(batches[0].bodies()[0].original_bytes(),bodies[14].original_bytes());
    assert_eq!(projection(&bodies,&windows)?["sources"].as_array().ok_or("complete source projection")?.len(),19);
    for (inherited,sizes,grants) in [(13,vec![5],1),(15,vec![4],1),(14,vec![4],1),(14,vec![6],1),(14,vec![5],16)] {
        assert!(delta_layout(&prior,&bodies,&windows,inherited,&sizes,grants).is_err());
    }
    let mut missing=windows.clone();missing.remove(old.iter().next().ok_or("old window")?);
    assert!(delta_layout(&prior,&bodies,&missing,14,&[5],1).is_err());
    Ok(())
}

#[test]
fn reordered_old_bytes_duplicated_new_bytes_and_missing_new_exposure_are_refused() -> Result<()> {
    let (prior,mut bodies,windows)=fixture()?;
    bodies.swap(0,1);assert!(delta_layout(&prior,&bodies,&windows,14,&[5],1).is_err());bodies.swap(0,1);
    let raw=bodies[0].original_bytes().to_vec();bodies[14]=PolicyEligibleToolExposureV2::from_original_bytes(&raw,Digest32::of_bytes(&raw))?;
    assert!(delta_layout(&prior,&bodies,&windows,14,&[5],1).is_err());
    assert!(delta_layout(&prior,&bodies[..14],&windows,14,&[],1).is_err());Ok(())
}
