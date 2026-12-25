"""The host invokes this helper explicitly after its own display and success checks."""
from importlib.metadata import version
from .memory import check


def visible(result,agent):
    check(agent is not None and result.is_complete is True and result.interruptions==[]
          and result.last_agent is agent)
    items = result.new_items
    raw = result.raw_responses
    check(type(items) is list and len(items)==1 and type(raw) is list and len(raw)==1)
    item = items[0]
    check(item.agent is agent and item.type=="message_output_item")
    group = raw[0].output
    check(type(group) is list and len(group)==1)
    def text(m):
        check(m.type=="message" and m.role=="assistant" and m.status=="completed"
              and type(m.id) is str and 0<len(m.id)<=256)
        check(type(m.content) is list and len(m.content)==1)
        out = m.content[0]
        check(out.type=="output_text" and type(out.text) is str and out.annotations==[])
        return m.id,out.text
    ref = text(item.raw_item)
    check(text(group[0])==ref and type(result.final_output) is str and ref[1]==result.final_output)
    return ref[1]


def final_answer(observer,source,event,make_result,agent,**grants):
    def read():
        check(version("openai-agents")=="0.28.0")
        return visible(make_result(),agent)
    return observer.observe(source,event,read,**grants)
