//! Executes native helper commands using the original owned containers.

use crate::CitationStreamParser;
use crate::ProposedPlanParser;
use crate::ProposedPlanSegment;
use crate::StreamTextChunk;
use crate::StreamTextParser;
use crate::hia_native_stream_text_helpers_wire as wire;
use crate::proposed_plan::PlanTag;
use crate::tagged_line_parser::TaggedLineSegment;
use wire::Action;
use wire::NativeResult;
use wire::Operation;
use wire::Request;

fn checked<T>(result: NativeResult<T>) -> T {
    result.unwrap_or_else(|reason| panic!("HIA stream text helper failed: {reason}"))
}

pub(super) fn is_empty<T>(chunk: &StreamTextChunk<T>) -> bool {
    checked(
        wire::call(Request {
            operation: Operation::Empty,
            selector: 0,
            state: 0,
            first: chunk.visible_text.len() as u64,
            second: chunk.extracted.len() as u64,
        })
        .and_then(|reply| match reply.action {
            Action::Empty(value) => Ok(value),
            _ => Err("empty query returned an effect command"),
        }),
    )
}

pub(super) fn strip_citations(text: &str) -> (String, Vec<String>) {
    let mut parser = CitationStreamParser::new();
    let mut state = 0;
    let mut output = None;
    let mut tail = None;
    for _ in 0..3 {
        let reply = checked(wire::call(Request {
            operation: Operation::Collect,
            selector: 0,
            state,
            first: 0,
            second: 0,
        }));
        state = reply.next_state;
        match reply.action {
            Action::CitationPush => output = Some(parser.push_str(text)),
            Action::CitationFinish => tail = Some(parser.finish()),
            Action::CitationReturn => {
                let mut output = checked(output.take().ok_or("citation output is absent"));
                let tail = checked(tail.take().ok_or("citation tail is absent"));
                output.visible_text.push_str(&tail.visible_text);
                output.extracted.extend(tail.extracted);
                return (output.visible_text, output.extracted);
            }
            _ => panic!("HIA stream text helper returned an invalid citation command"),
        }
    }
    panic!("HIA stream text helper did not finish citation collection")
}

pub(super) fn strip_proposed_plan_blocks(text: &str) -> String {
    let mut parser = ProposedPlanParser::new();
    let mut state = 0;
    let mut output = None;
    let mut tail = None;
    for _ in 0..3 {
        let reply = checked(wire::call(Request {
            operation: Operation::Collect,
            selector: 1,
            state,
            first: 0,
            second: 0,
        }));
        state = reply.next_state;
        match reply.action {
            Action::PlanPush => output = Some(parser.push_str(text).visible_text),
            Action::PlanFinish => tail = Some(parser.finish()),
            Action::PlanReturn => {
                let mut output = checked(output.take().ok_or("plan visible output is absent"));
                let tail = checked(tail.take().ok_or("plan visible tail is absent"));
                output.push_str(&tail.visible_text);
                drop(tail);
                return output;
            }
            _ => panic!("HIA stream text helper returned an invalid plan collection command"),
        }
    }
    panic!("HIA stream text helper did not finish plan collection")
}

pub(super) fn extract_proposed_plan_text(text: &str) -> Option<String> {
    let mut parser = ProposedPlanParser::new();
    let mut plan_text = String::new();
    let mut state = 0;
    // Keep the original eager push/finish iterator expression. HIA owns each
    // segment effect and the final Option selection.
    for segment in parser
        .push_str(text)
        .extracted
        .into_iter()
        .chain(parser.finish().extracted)
    {
        let selector = match &segment {
            ProposedPlanSegment::Normal(_) => 0,
            ProposedPlanSegment::ProposedPlanStart => 1,
            ProposedPlanSegment::ProposedPlanDelta(_) => 2,
            ProposedPlanSegment::ProposedPlanEnd => 3,
        };
        let reply = checked(wire::call(Request {
            operation: Operation::Extract,
            selector,
            state,
            first: 0,
            second: 0,
        }));
        state = reply.next_state;
        match reply.action {
            Action::ExtractIgnore => {}
            Action::ExtractClear => plan_text.clear(),
            Action::ExtractAppend => {
                let ProposedPlanSegment::ProposedPlanDelta(delta) = segment else {
                    panic!("HIA stream text helper requested an absent plan delta")
                };
                plan_text.push_str(&delta);
            }
            _ => panic!("HIA stream text helper returned an invalid extraction command"),
        }
    }
    let reply = checked(wire::call(Request {
        operation: Operation::Extract,
        selector: 4,
        state,
        first: 0,
        second: 0,
    }));
    match reply.action {
        Action::ExtractNone => {
            drop(plan_text);
            None
        }
        Action::ExtractSome => Some(plan_text),
        _ => panic!("HIA stream text helper did not finish extraction"),
    }
}

pub(super) fn map_segments(
    segments: Vec<TaggedLineSegment<PlanTag>>,
) -> StreamTextChunk<ProposedPlanSegment> {
    let mut output = StreamTextChunk::default();
    for segment in segments {
        let selector = match &segment {
            TaggedLineSegment::Normal(_) => 0,
            TaggedLineSegment::TagStart(PlanTag::ProposedPlan) => 1,
            TaggedLineSegment::TagDelta(PlanTag::ProposedPlan, _) => 2,
            TaggedLineSegment::TagEnd(PlanTag::ProposedPlan) => 3,
        };
        let reply = checked(wire::call(Request {
            operation: Operation::Map,
            selector,
            state: 0,
            first: 0,
            second: 0,
        }));
        let mapped = match (reply.action, segment) {
            (Action::MapNormal, TaggedLineSegment::Normal(text)) => {
                output.visible_text.push_str(&text);
                ProposedPlanSegment::Normal(text)
            }
            (Action::MapStart, TaggedLineSegment::TagStart(PlanTag::ProposedPlan)) => {
                ProposedPlanSegment::ProposedPlanStart
            }
            (Action::MapDelta, TaggedLineSegment::TagDelta(PlanTag::ProposedPlan, text)) => {
                ProposedPlanSegment::ProposedPlanDelta(text)
            }
            (Action::MapEnd, TaggedLineSegment::TagEnd(PlanTag::ProposedPlan)) => {
                ProposedPlanSegment::ProposedPlanEnd
            }
            _ => panic!("HIA stream text helper mapping does not match the owned segment"),
        };
        output.extracted.push(mapped);
    }
    output
}
