"""Local unit tests of the stream summary and strict probe receipt check."""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import reg118_probe as p
from reg118_observe import summary


def frame(text,final,tool):
    events=[dict(type="response.output_text.delta",delta=text),
            dict(type="response.output_text.done",text=final),
            dict(type="response.completed",response=dict(output=[dict(type="message",content=[
                dict(type="output_text",text=final)])]))]
    if tool:
        events.insert(1,dict(type="response.output_item.added",item=dict(type="function_call")))
    return summary(200,events)


def main():
    with TemporaryDirectory() as d:
        root=Path(d)
        for n,(text,final,tool) in enumerate([("READY","READY",False),("READY ","READY ",False),
                                              ("READY","ready",False),("READY","READY",True)]):
            record=frame(text,final,tool)
            with patch.object(p,"live",return_value=nullcontext(1000)), \
                 patch.object(p,"observe",return_value=nullcontext((2000,[record]))), \
                 patch.object(p.subprocess,"run") as child:
                try:
                    p.run(root,root,"observed",root/str(n))
                except ValueError:
                    assert n>0
                else:
                    assert n==0
                assert child.call_count==1
                assert child.call_args.kwargs["env"]["HEPTA_LOCAL_PROVIDER_BASE_URL"]=="http://127.0.0.1:2000/v1"
                assert json.loads((root/str(n)/"records.json").read_bytes())==[record]
    print(json.dumps(dict(positive=1,rejected=3)))


if __name__=="__main__":
    main()
