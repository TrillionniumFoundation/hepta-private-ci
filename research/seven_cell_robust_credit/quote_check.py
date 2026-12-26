"""Exercise a real stdio server with an independent, bounded client."""
from pathlib import Path
import json
import subprocess
import sys
from sense_prepare import HERE,check,digest,dump,pin

PRICES = [13,29,17,43,31,7,11,19]


def test():
    tool = HERE/"quote_tool.py"
    inbox = []
    def send(method,params):
        inbox.append(dict(jsonrpc="2.0",id=len(inbox),method=method,params=params))
    send("initialize",dict(protocolVersion="2025-06-18",capabilities={},clientInfo=dict(name="local",version="1")))
    send("tools/list",{})
    for row in range(8):
        send("tools/call",dict(name="quote",arguments={"row":row}))
    bad = [dict(name="quote",arguments={"row":i}) for i in (-1,8,True,"1",None,1.0)]
    bad.extend((dict(name="quote",arguments={}),dict(name="quote",arguments={"row":1,"extra":2}),
                dict(name="invalid",arguments={"row":1})))
    for params in bad:
        send("tools/call",params)
    send("unknown",{})
    frames = list(map(dump,inbox))
    frames.insert(1,dump(dict(jsonrpc="2.0",method="notifications/initialized")))
    args = [sys.executable,"-B","-I","-S",tool]
    response = subprocess.run(args,input=b"".join(frames),capture_output=True,timeout=10,check=True)
    output = [json.loads(k) for k in response.stdout.splitlines()]
    check(not response.stderr and len(output)==len(inbox),"delivery")
    for i,reply in enumerate(output):
        check(reply["id"]==i and reply["jsonrpc"]=="2.0","identity")
    check(output[0]["result"]["protocolVersion"]=="2025-06-18","initialize")
    tools = output[1]["result"]["tools"]
    check(len(tools)==1 and tools[0]["annotations"]["readOnlyHint"],"surface")
    for reply,price in zip(output[2:10],PRICES,strict=True):
        actual = reply["result"]
        check(not actual["isError"] and actual["content"]==[dict(type="text",text="quote-units="+str(price))],"values")
    for reply in output[10:-1]:
        check(reply["result"]==dict(content=[dict(type="text",text="unavailable")],isError=True),"refusal")
    check(output[-1]["error"]["code"]==-32601,"method")
    return dict(code=digest(Path(__file__)),tool=digest(tool),protocol="2025-06-18",requests=len(inbox),
                matched=len(PRICES),invalid=len(bad),unknown=1,notifications=1,outputs=pin(dump(output)))


if __name__=="__main__":
    print(json.dumps(test(),indent=2,sort_keys=True))
