//! Exact set-persistence counterexamples; all rows here are authored data.
//! No Memory grant, Artifact publication or current authority is fabricated.
use super::*;
use serde_json::json;

fn row(id:&str) -> Value {
    json!({"owner":"authored-owner","policy_id":id,"policy_revision":1,
        "consumer":"authored-consumer","consumer_workspace":"authored-workspace", "expires_at_unix_seconds":90,
        "memory":{"id":{"memory_id":id,"revision":1},"content":"same public observation", "citations":[id]},
        "source_support_sha256":"authored-support","original_citation_metadata_utf8":["authored-metadata"]})
}

#[test]
fn inherited_exact_grants_survive_an_additional_task_and_equal_text_cannot_replace_them() -> Result<()> {
    let old=row("original-grant");let next=row("new-task-grant");
    let one=ToolGrantObligationsV1::AuthoredRoot.advance(std::slice::from_ref(&old),true)?;
    assert_eq!(one.original_rows()?,(vec![old.clone()],true));
    one.require_current_rows(&[old.clone(),next.clone()],true)?;
    assert!(one.require_current_rows(std::slice::from_ref(&next),true).is_err());
    for (pointer,value) in [("/owner",json!("other-owner")),("/policy_id",json!("repacked-grant")),
        ("/policy_revision",json!(2)),("/consumer",json!("other-consumer")),("/expires_at_unix_seconds",json!(180)),
        ("/memory/id/revision",json!(2)),("/memory/citations",json!(["different-citation"])),
        ("/original_citation_metadata_utf8",json!(["different-metadata"]))] {
        let mut changed=old.clone();*changed.pointer_mut(pointer).ok_or("authored field")?=value;
        assert!(one.require_current_rows(&[changed,next.clone()],true).is_err(),"{pointer}");
    }
    let two=one.advance(&[old.clone(),next.clone()],true)?;
    two.require_current_rows(&[next.clone(),old.clone()],true)?;
    assert!(two.advance(&[old],true).is_err());Ok(())
}

#[test]
fn missing_original_proof_legacy_repacking_and_unpacking_are_closed_refusals() -> Result<()> {
    let rows=vec![row("original")];
    for batched in [false,true] {
        assert!(ToolGrantObligationsV1::ManifestOnly.require_current_rows(&rows,batched).is_err());
    }
    assert!(ToolGrantObligationsV1::AuthoredRoot.original_rows().is_err());
    assert!(ToolGrantObligationsV1::ManifestOnly.original_rows().is_err());
    let legacy=ToolGrantObligationsV1::AuthoredRoot.advance(&rows,false)?;
    legacy.require_current_rows(&rows,false)?;
    assert!(legacy.require_current_rows(&rows,true).is_err());
    assert!(legacy.advance(&rows,true).is_err());
    let batch=ToolGrantObligationsV1::AuthoredRoot.advance(&rows,true)?;
    assert!(batch.require_current_rows(&rows,false).is_err());
    assert!(batch.advance(&rows,false).is_err());Ok(())
}

#[test]
fn duplicate_or_over_limit_grants_never_expand_the_existing_native_scope() -> Result<()> {
    let rows=vec![row("duplicate");2];
    assert!(ToolGrantObligationsV1::AuthoredRoot.advance(&rows,true).is_err());
    let rows=(0..17).map(|i|row(&format!("grant-{i}"))).collect::<Vec<_>>();
    assert!(ToolGrantObligationsV1::AuthoredRoot.advance(&rows,true).is_err());
    assert!(ToolGrantObligationsV1::from_complete(&[],&[],"authored-scope").is_err());Ok(())
}
