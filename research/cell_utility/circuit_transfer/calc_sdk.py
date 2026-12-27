"""Execute the four frozen student policies through offline Agents SDK function calls."""
import asyncio
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import re
import sys

from agents import ModelResponse,Usage,Runner,function_tool
from agents.tracing import set_trace_provider
from agents.tracing.provider import DefaultTraceProvider
from agents import set_tracing_disabled
from openai.types.responses import ResponseFunctionToolCall
from sdk_fixture import Script,actor,reply,MARK,OFFLINE
from calc_stream import ARMS,N,queries
import calc_program as p

check = p.check
PIN = "a759543f07d21178459f538f7209ee9207d0646228f916b90211ad4f074c3a3f"
STUDENT = ARMS[:4]


def fraction(s):
    check(type(s) is str and re.fullmatch(r"-?[0-9]{1,39}(/[1-9][0-9]{0,38})?",s),"operand")
    v = F(s)
    check(str(v)==s and max(v.numerator.bit_length(),v.denominator.bit_length())<=128,"canonical")
    return v


class Desk:
    def __init__(self):
        self.observed = []

        @function_tool(name_override="arithmetic",failure_error_function=None)
        async def tool(op:str,left:str,right:str)->str:
            """Evaluate one local rational operation with no external resources."""
            a,b = fraction(left),fraction(right)
            try:
                value = str(p.calc(op,a,b))
            except ValueError:
                value = "invalid"
            self.observed.append([op,left,right,value])
            return value
        self.tools = [tool]


class Executor(Script):
    def __init__(self,program,slots):
        super().__init__(program)
        self.slots = slots

    async def get_response(self,system_instructions,input,*args,**kwargs):
        responses = [row["output"] for row in input if isinstance(row,dict) and row.get("type")=="function_call_output"]
        check(len(responses)==self.index,"causal return")
        if responses and (responses[-1]=="invalid" or self.index==len(self.steps)):
            item = reply(responses[-1])
        else:
            op,left,right = self.steps[self.index]
            actual = list(map(fraction,responses))
            x,y = (p.read(ref,self.slots,actual) for ref in (left,right))
            self.index += 1
            item = ResponseFunctionToolCall(type="function_call",call_id="public"+str(self.index),
                        name="arithmetic",arguments=p.canonical(dict(op=op,left=str(x),right=str(y))))
        return ModelResponse(output=[item],usage=Usage(),response_id=None)


async def run_one(program,slots):
    check(1<=len(program)<=p.MAXIMUM,"size")
    desk = Desk()
    agent = actor(Executor(program,slots),desk)
    result = await Runner.run(agent,MARK,run_config=OFFLINE,max_turns=len(program)+1)
    check(not result.interruptions and result.final_output==desk.observed[-1][3],"final")
    return (None if result.final_output=="invalid" else result.final_output),desk.observed


def verify_chain(program,values,steps):
    check(len(steps)<=len(program))
    history = []
    for i,(op,left,right,result) in enumerate(steps):
        code,a,b = program[i]
        check(op==code and left==str(p.read(a,values,history)) and right==str(p.read(b,values,history)),"argument")
        try:
            z = p.calc(op,fraction(left),fraction(right))
        except ValueError:
            check(result=="invalid" and i==len(steps)-1,"failure")
            return None
        check(str(z)==result,"return")
        history.append(z)
    check(len(program)==len(steps),"partial")
    return str(history[-1])


def init():
    check(version("openai-agents")=="0.30.0" and version("openai")=="3.76.1")
    set_trace_provider(DefaultTraceProvider())
    set_tracing_disabled(True)


async def replay(root,seals,limit=0):
    raw = (p.HERE/"calc_stream.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN)
    log = json.loads(raw)
    data = p.data(root)
    questions = queries(data["test"])
    counts = {a:[0]*5 for a in STUDENT}
    fingerprints = []
    processed = 0
    for b,r in enumerate(log["rounds"]):
        src = (seals/("batch%d.json"%b)).read_bytes()
        check(sha256(src).hexdigest()==r["seal"])
        block = json.loads(src)
        check([j for j,_ in block]==[j for j in range(N) if j*8//N==b])
        rows = []
        for j,outputs in block:
            slots = p.features(questions[j]).values
            for i,name in enumerate(STUDENT):
                counts[name][0] += 1
                if outputs[i] is None:
                    continue
                origin,owner,plan,calls,expected = outputs[i]
                value,observed = await run_one(plan,slots)
                check(verify_chain(plan,slots,observed)==value==expected and len(observed)==calls,"student changed")
                rows.append([j,name,value,observed])
                processed += 1
                if limit and processed>=limit:
                    return dict(smoke=processed)
        fingerprints.append(p.digest(rows))
        # Only the scorer gets answers, after the competing executions in the batch.
        for j,name,value,observed in rows:
            truth = str(p.final(json.loads(data["test"][j+1])["answer"]))
            z = counts[name]
            z[1] += 1
            z[2] += int(value is not None)
            z[3] += int(value==truth)
            z[4] += len(observed)
    check(all(log["total"][k][:5]==v for k,v in counts.items()))
    return dict(agents=version("openai-agents"),openai=version("openai"),provider_calls=0,
                runners=processed,commands=sum(v[4] for v in counts.values()),counts=counts,
                batch_receipts=fingerprints,production=False)


if __name__=="__main__":
    init()
    print(p.canonical(asyncio.run(replay(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else 0))))
