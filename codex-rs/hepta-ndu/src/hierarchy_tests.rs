use codex_hepta_types::Generation;

use super::*;

fn id(value: &str) -> Result<StableId, Box<dyn StdError>> {
    Ok(StableId::new(value)?)
}

fn snapshot() -> Result<HierarchySnapshotV1, Box<dyn StdError>> {
    Ok(HierarchySnapshotV1::try_new(
        id("hierarchy-a")?,
        /*revision*/ 7,
        vec![
            HierarchyNodeV1 {
                subject_id: id("episode-a")?,
                parent_subject_id: Some(id("agent-a")?),
                subject_class: SubjectClass::Episode,
            },
            HierarchyNodeV1 {
                subject_id: id("system")?,
                parent_subject_id: None,
                subject_class: SubjectClass::System,
            },
            HierarchyNodeV1 {
                subject_id: id("agent-a")?,
                parent_subject_id: Some(id("domain-a")?),
                subject_class: SubjectClass::Agent,
            },
            HierarchyNodeV1 {
                subject_id: id("domain-a")?,
                parent_subject_id: Some(id("system")?),
                subject_class: SubjectClass::Domain,
            },
            HierarchyNodeV1 {
                subject_id: id("domain-b")?,
                parent_subject_id: Some(id("system")?),
                subject_class: SubjectClass::Domain,
            },
        ],
    )?)
}

fn update(
    subject: &str,
    parent: Option<&str>,
    class: SubjectClass,
    artifact: &str,
) -> Result<UpdateGeneration, Box<dyn StdError>> {
    Ok(UpdateGeneration {
        generation: Generation::new(/*value*/ 9)?,
        subject_id: id(subject)?,
        parent_subject_id: parent.map(id).transpose()?,
        subject_class: class,
        artifact_id: id(artifact)?,
    })
}

#[test]
fn snapshot_rejects_non_immediate_and_missing_parent_edges() -> Result<(), Box<dyn StdError>> {
    assert!(matches!(
        HierarchySnapshotV1::try_new(
            id("bad")?,
            /*revision*/ 1,
            vec![
                HierarchyNodeV1 {
                    subject_id: id("system")?,
                    parent_subject_id: None,
                    subject_class: SubjectClass::System,
                },
                HierarchyNodeV1 {
                    subject_id: id("agent")?,
                    parent_subject_id: Some(id("system")?),
                    subject_class: SubjectClass::Agent,
                },
            ],
        ),
        Err(HierarchyValidationErrorV1::InvalidParentClass(_))
    ));
    Ok(())
}

#[test]
fn snapshot_binding_rejects_any_ancestor_descendant_same_generation()
-> Result<(), Box<dyn StdError>> {
    let snapshot = snapshot()?;
    let updates = vec![
        update("domain-a", Some("system"), SubjectClass::Domain, "a")?,
        update("episode-a", Some("agent-a"), SubjectClass::Episode, "b")?,
    ];
    assert!(matches!(
        validate_staged_updates_against_snapshot(
            &snapshot,
            snapshot.revision,
            snapshot.snapshot_digest,
            &updates,
        ),
        Err(HierarchyValidationErrorV1::AncestorConflict { .. })
    ));
    Ok(())
}

#[test]
fn unrelated_branches_can_advance_in_the_same_generation() -> Result<(), Box<dyn StdError>> {
    let snapshot = snapshot()?;
    let updates = vec![
        update("agent-a", Some("domain-a"), SubjectClass::Agent, "a")?,
        update("domain-b", Some("system"), SubjectClass::Domain, "b")?,
    ];
    validate_staged_updates_against_snapshot(
        &snapshot,
        snapshot.revision,
        snapshot.snapshot_digest,
        &updates,
    )?;
    Ok(())
}

#[test]
fn update_must_match_the_authenticated_snapshot_revision_and_edge() -> Result<(), Box<dyn StdError>>
{
    let snapshot = snapshot()?;
    let mismatch = update("agent-a", Some("domain-b"), SubjectClass::Agent, "a")?;
    assert!(matches!(
        validate_staged_updates_against_snapshot(
            &snapshot,
            snapshot.revision,
            snapshot.snapshot_digest,
            &[mismatch],
        ),
        Err(HierarchyValidationErrorV1::UpdateRelationMismatch(_))
    ));
    assert!(matches!(
        validate_staged_updates_against_snapshot(
            &snapshot,
            snapshot.revision + 1,
            snapshot.snapshot_digest,
            &[],
        ),
        Err(HierarchyValidationErrorV1::RevisionMismatch)
    ));
    Ok(())
}
