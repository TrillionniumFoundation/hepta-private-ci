use super::AssistantTextChunk;
use super::AssistantTextStreamParser;
use crate::ProposedPlanSegment;
use pretty_assertions::assert_eq;

#[test]
fn finish_preserves_a_plan_end_with_no_visible_tail() {
    let mut parser = AssistantTextStreamParser::new(true);
    let first = parser.push_str("<proposed_plan>\nbody\n");
    assert_eq!(first.visible_text, "");
    assert_eq!(
        first.plan_segments,
        vec![
            ProposedPlanSegment::ProposedPlanStart,
            ProposedPlanSegment::ProposedPlanDelta("body\n".to_owned()),
        ]
    );
    let tail = parser.finish();
    assert_eq!(
        tail,
        AssistantTextChunk {
            plan_segments: vec![ProposedPlanSegment::ProposedPlanEnd],
            ..AssistantTextChunk::default()
        }
    );
    assert!(parser.finish().is_empty());
}

#[test]
fn finished_parser_can_receive_another_citation_and_plan() {
    let mut parser = AssistantTextStreamParser::new(true);
    parser.push_str("<proposed_plan>\nold");
    parser.finish();
    let second = parser.push_str("new<oai-mem-citation>doc</oai-mem-citation>\n");
    assert_eq!(
        second,
        AssistantTextChunk {
            visible_text: "new\n".to_owned(),
            citations: vec!["doc".to_owned()],
            plan_segments: vec![ProposedPlanSegment::Normal("new\n".to_owned())],
        }
    );
    assert!(parser.finish().is_empty());
}

#[test]
fn empty_citation_payloads_and_plan_barriers_are_not_empty_chunks() {
    for chunk in [
        AssistantTextChunk {
            citations: vec![String::new()],
            ..AssistantTextChunk::default()
        },
        AssistantTextChunk {
            plan_segments: vec![ProposedPlanSegment::ProposedPlanEnd],
            ..AssistantTextChunk::default()
        },
        AssistantTextChunk {
            plan_segments: vec![ProposedPlanSegment::Normal(String::new())],
            ..AssistantTextChunk::default()
        },
    ] {
        assert!(!chunk.is_empty());
    }
    assert!(AssistantTextChunk::default().is_empty());
}

#[test]
fn citation_removal_can_join_the_two_halves_of_a_plan_marker() {
    let mut parser = AssistantTextStreamParser::new(true);
    let out = parser.push_str("<pro<oai-mem-citation>x</oai-mem-citation>posed_plan>\nbody\n");
    assert_eq!(out.citations, vec!["x".to_owned()]);
    assert_eq!(out.visible_text, "");
    assert_eq!(
        out.plan_segments,
        vec![
            ProposedPlanSegment::ProposedPlanStart,
            ProposedPlanSegment::ProposedPlanDelta("body\n".to_owned()),
        ]
    );
    assert_eq!(
        parser.finish().plan_segments,
        vec![ProposedPlanSegment::ProposedPlanEnd]
    );
}

#[test]
fn ordinary_mode_preserves_plan_markup_after_citation_stripping() {
    let mut parser = AssistantTextStreamParser::new(false);
    let out = parser
        .push_str("<proposed_plan>\n<oai-mem-citation></oai-mem-citation>body\n</proposed_plan>");
    assert_eq!(
        out,
        AssistantTextChunk {
            visible_text: "<proposed_plan>\nbody\n</proposed_plan>".to_owned(),
            citations: vec![String::new()],
            plan_segments: Vec::new(),
        }
    );
    assert!(parser.finish().is_empty());
}
