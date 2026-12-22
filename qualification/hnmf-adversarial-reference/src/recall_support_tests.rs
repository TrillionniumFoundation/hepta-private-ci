use super::tests::cue;
use super::tests::event;
use super::tests::fabric;
use super::*;
use hnmf_reference::ReferenceModalityKind;

fn fabric_with_edge_support(
    relation: ReferenceSynapseRelation,
    valid_from: i64,
    valid_to: Option<i64>,
    tombstoned: bool,
    also_live_support: bool,
) -> HardenedFabric {
    let mut value = fabric();
    value.runtime.leak_ppm = 0;
    value.runtime.maximum_recurrent_steps = 2;

    let mut support = event(3, 3, &[ReferenceModalityKind::Text], &["edge-only"]);
    support.valid_from_unix_ms = valid_from;
    support.valid_to_unix_ms = valid_to;
    support.tombstoned = tombstoned;
    value.insert_event(support).expect("valid support event");

    let mut edge = value
        .synapses
        .remove(&(1, 2, ReferenceSynapseRelation::Associative))
        .expect("fixture edge");
    edge.relation = relation;
    edge.weight_ppm = 100_000;
    edge.support_events = BTreeSet::from([3]);
    if also_live_support {
        edge.support_events.insert(1);
    }
    value.insert_synapse(edge).expect("valid supported edge");
    value
}

#[test]
fn unreadable_support_cannot_affect_independently_selected_nodes() {
    for relation in [
        ReferenceSynapseRelation::Associative,
        ReferenceSynapseRelation::Contradicts,
    ] {
        for (valid_from, valid_to, tombstoned) in [
            (1, Some(9), false),
            (1, Some(10), false),
            (11, None, false),
            (1, None, true),
        ] {
            let with_edge =
                fabric_with_edge_support(relation, valid_from, valid_to, tombstoned, false);
            let mut without_edge = with_edge.clone();
            without_edge.synapses.clear();
            let query = cue(&["door", "alarm"]);
            let actual = with_edge.recall(&query).expect("readable node fixture");
            let expected = without_edge.recall(&query).expect("edge-free fixture");

            assert_eq!(actual.expanded_node_ids, vec![1, 2]);
            assert_eq!(actual.packet.active_nodes.len(), 2);
            assert_eq!(
                actual, expected,
                "unreadable edge: {relation:?}, from={valid_from}, to={valid_to:?}, tombstoned={tombstoned}"
            );
        }
    }
}

#[test]
fn any_live_support_preserves_contributions_and_contradictions() {
    for relation in [
        ReferenceSynapseRelation::Associative,
        ReferenceSynapseRelation::Contradicts,
    ] {
        for (valid_from, valid_to, also_live_support) in [
            (1, None, false),
            (10, None, false),
            (1, Some(11), false),
            (1, Some(10), true),
        ] {
            let with_edge =
                fabric_with_edge_support(relation, valid_from, valid_to, false, also_live_support);
            let mut without_edge = with_edge.clone();
            without_edge.synapses.clear();
            let query = cue(&["door", "alarm"]);
            let actual = with_edge.recall(&query).expect("live edge fixture");
            let expected = without_edge.recall(&query).expect("edge-free fixture");

            assert_eq!(actual.packet.active_nodes.len(), 2);
            assert_ne!(actual.packet.active_nodes, expected.packet.active_nodes);
            assert!(actual.packet.activation_paths.iter().any(|path| {
                path.source == 1
                    && path.target == 2
                    && path.relation == relation
                    && path.contribution_ppm != 0
            }));
            if relation == ReferenceSynapseRelation::Contradicts {
                assert_eq!(
                    actual.packet.contradictions,
                    vec![ReferenceContradiction { left: 1, right: 2 }]
                );
                assert_eq!(
                    actual.packet.abstain,
                    Some(ReferenceRecallAbstainReason::UnresolvedContradiction)
                );
            } else {
                assert!(actual.packet.contradictions.is_empty());
                assert_eq!(actual.packet.abstain, None);
            }
        }
    }
}
