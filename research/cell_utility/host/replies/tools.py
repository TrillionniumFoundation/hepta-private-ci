"""Opt-in answer handoff after independent durable structural learning. No global hooks."""
from dataclasses import dataclass
from importlib.metadata import version
from types import SimpleNamespace
from host.adapter.live import VisibleRun
from host.adapter.projection import TARGET
from stream_owner import opaque
from .memory import Answers,Receipt,Rejected,check
from .terminal import visible


def answer_source(source):
    """Use this binding for an answer permit within one controller workspace."""
    return bytes.fromhex(opaque(source))


@dataclass(frozen=True)
class Completion:
    structure: str
    answer: str
    receipt: Receipt | None = None


def finish(stream,make_result,answers,displayed,*,structure_approved=False,answer_approved=False,
           success=False,learn=None,score=None,cancelled=None):
    """Trusted owner only. Structural exceptions propagate. A missing answer is never backfilled."""
    check(type(stream) is VisibleRun)
    agent = stream.sink._agent
    channel = stream.sink.channel
    source = bytes.fromhex(channel._source)
    unit = bytes.fromhex(channel._session._unit)
    result = None

    def terminal():
        nonlocal result
        result = make_result()
        return result

    status = stream.finish(terminal,accepted=structure_approved,success=success)
    if status!='learned' or success is not True or answer_approved is not True:
        return Completion(status,'skipped')

    def plain():
        # Structural finish already verified item ordering, call/output pairing,
        # turn boundaries and the final message id. Recheck terminal equality.
        check(version('openai-agents')==TARGET)
        last = SimpleNamespace(is_complete=result.is_complete,interruptions=result.interruptions,
                               last_agent=result.last_agent,new_items=[result.new_items[-1]],
                               raw_responses=[result.raw_responses[-1]],final_output=result.final_output)
        terminal_text = visible(last,agent)
        text = displayed()
        check(type(text) is str and terminal_text==text)
        return text

    try:
        check(type(answers) is Answers and callable(displayed))
        record = answers.observe(source,unit,plain,accepted=True,success=True,learn=learn,score=score,
                                 cancelled=cancelled)
    except Rejected:
        return Completion(status,'withheld')
    except Exception:
        # The structure is durable. Unknown errors cannot establish reply commit state.
        # Never pass a potentially sensitive exception string to the caller.
        return Completion(status,'unknown')
    return Completion(status,record.outcome,record)
