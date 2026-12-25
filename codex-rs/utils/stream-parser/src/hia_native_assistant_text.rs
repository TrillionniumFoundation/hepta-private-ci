//! Executes HIA composition commands; strings and child parsers stay borrowed.

use crate::AssistantTextChunk;
use crate::CitationStreamParser;
use crate::ProposedPlanParser;
use crate::ProposedPlanSegment;
use crate::StreamTextChunk;
use crate::StreamTextParser;
use crate::hia_native_assistant_text_wire as wire;
use wire::Action;
use wire::NativeResult;
use wire::Observation;
use wire::Operation;
use wire::Request;

enum ExtractionKind {
    Citations,
    PlanSegments,
}

fn observed<T>(chunk: &StreamTextChunk<T>, kind: ExtractionKind) -> Observation {
    let count = chunk.extracted.len() as u64;
    let (citations, segments) = match kind {
        ExtractionKind::Citations => (count, 0),
        ExtractionKind::PlanSegments => (0, count),
    };
    Observation {
        visible_bytes: chunk.visible_text.len() as u64,
        citations,
        segments,
    }
}

pub(super) fn is_empty(chunk: &AssistantTextChunk) -> bool {
    let result = wire::call(Request {
        operation: Operation::IsEmpty,
        plan_mode: false,
        phase: 0,
        observed: Observation {
            visible_bytes: chunk.visible_text.len() as u64,
            citations: chunk.citations.len() as u64,
            segments: chunk.plan_segments.len() as u64,
        },
    })
    .and_then(|reply| match reply.action {
        Action::Empty(value) => Ok(value),
        _ => Err("native assistant is_empty returned a parser command"),
    });
    result.unwrap_or_else(|reason| panic!("HIA assistant composition failed: {reason}"))
}

pub(super) fn run(
    citations: &mut CitationStreamParser,
    plan: &mut ProposedPlanParser,
    plan_mode: bool,
    operation: Operation,
    input: &str,
) -> AssistantTextChunk {
    execute(citations, plan, plan_mode, operation, input)
        .unwrap_or_else(|reason| panic!("HIA assistant composition failed: {reason}"))
}

fn compose(
    citation: Option<StreamTextChunk<String>>,
    parsed: Option<StreamTextChunk<ProposedPlanSegment>>,
) -> NativeResult<AssistantTextChunk> {
    let citation = citation.ok_or("assistant command has no citation result")?;
    let parsed = parsed.ok_or("assistant command has no plan result")?;
    Ok(AssistantTextChunk {
        visible_text: parsed.visible_text,
        citations: citation.extracted,
        plan_segments: parsed.extracted,
    })
}

fn execute(
    citations: &mut CitationStreamParser,
    plan: &mut ProposedPlanParser,
    plan_mode: bool,
    operation: Operation,
    input: &str,
) -> NativeResult<AssistantTextChunk> {
    let mut phase = 0;
    let mut observation = Observation::default();
    let mut citation = None;
    let mut parsed = None;
    let mut tail = None;
    for _ in 0..4 {
        let reply = wire::call(Request {
            operation,
            plan_mode,
            phase,
            observed: observation,
        })?;
        phase = reply.next_phase;
        match reply.action {
            Action::CitationPush => {
                let chunk = citations.push_str(input);
                observation = observed(&chunk, ExtractionKind::Citations);
                citation = Some(chunk);
            }
            Action::CitationFinish => {
                let chunk = citations.finish();
                observation = observed(&chunk, ExtractionKind::Citations);
                citation = Some(chunk);
            }
            Action::ReturnCitation => {
                let chunk = citation.ok_or("assistant command has no citation result")?;
                return Ok(AssistantTextChunk {
                    visible_text: chunk.visible_text,
                    citations: chunk.extracted,
                    plan_segments: Vec::new(),
                });
            }
            Action::PlanPush => {
                let cited = citation
                    .as_ref()
                    .ok_or("assistant plan command has no citation input")?;
                let chunk = plan.push_str(&cited.visible_text);
                observation = observed(&chunk, ExtractionKind::PlanSegments);
                parsed = Some(chunk);
            }
            Action::ReturnPlan => return compose(citation, parsed),
            Action::PlanFinish => {
                let chunk = plan.finish();
                observation = observed(&chunk, ExtractionKind::PlanSegments);
                tail = Some(chunk);
            }
            Action::ReturnPlanWithTail => {
                let mut parsed = parsed.ok_or("assistant append has no plan result")?;
                let mut tail = tail.ok_or("assistant append has no tail result")?;
                parsed.visible_text.push_str(&tail.visible_text);
                parsed.extracted.append(&mut tail.extracted);
                return compose(citation, Some(parsed));
            }
            Action::ReturnPlanWithoutTail => {
                let _tail = tail.ok_or("assistant return has no tail result")?;
                return compose(citation, parsed);
            }
            Action::Empty(_) => {
                return Err("native assistant parser returned an is_empty result");
            }
        }
    }
    Err("native assistant composition did not terminate")
}
