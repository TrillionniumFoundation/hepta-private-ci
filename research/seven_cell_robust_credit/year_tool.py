"""Read only the observation for a single authorized request from a loopback test fixture."""
import json
import sys

from pathlib import Path

TOOL = dict(name="annual",description="Read the currently offered annual observation by series and step.",
            inputSchema={"type":"object","required":["series","step"],"additionalProperties":False,
                         "properties":{"series":{"type":"integer","minimum":1,"maximum":23000},
                                       "step":{"type":"integer","minimum":0,"maximum":4}}},
            annotations=dict(readOnlyHint=True,destructiveHint=False,openWorldHint=False))


def result(message):
    method = message["method"]
    params = message.get("params",{})
    if method=="initialize":
        return dict(protocolVersion=params["protocolVersion"],capabilities={"tools":{}},
                    serverInfo=dict(name="hepta-test-annual",version="1"))
    if method=="ping":
        return {}
    if method=="tools/list":
        return {"tools":[TOOL]}
    if method=="tools/call":
        args = params.get("arguments",{})
        row,step,value = json.loads(Path(sys.argv[1]).read_bytes())
        ok = (params.get("name")=="annual" and args==dict(series=row,step=step)
              and all(type(v) is int for v in (args.get("series"),args.get("step"),value))
              and 1<=row<=23000 and 0<=step<5 and abs(value)<=1<<50)
        text = "annual="+str(value) if ok else "unavailable"
        return dict(content=[dict(type="text",text=text)],isError=not ok)
    if method=="resources/list":
        return {"resources":[]}
    if method=="resources/templates/list":
        return {"resourceTemplates":[]}
    if method=="prompts/list":
        return {"prompts":[]}
    return None


def main():
    while True:
        raw = sys.stdin.buffer.readline(65537)
        if not raw:
            return
        if len(raw)>65536 or not raw.endswith(b"\n"):
            raise ValueError("frame")
        message = json.loads(raw)
        if "id" not in message:
            continue
        response = dict(jsonrpc="2.0",id=message["id"])
        data = result(message)
        if data is None:
            response["error"] = dict(code=-32601,message="unsupported")
        else:
            response["result"] = data
        print(json.dumps(response,separators=(",",":")),flush=True)


if __name__=="__main__":
    main()
