"""A bounded read-only quote tool for a local test MCP client. No network or file access."""
import json
import sys

PRICES = (13,29,17,43,31,7,11,19)
TOOL = dict(name="quote",description="Return the price in units for a single catalogue row.",
            inputSchema={"type":"object","required":["row"],"additionalProperties":False,
                         "properties":{"row":{"type":"integer","minimum":0,"maximum":7}}},
            annotations=dict(readOnlyHint=True,destructiveHint=False,openWorldHint=False))


def result(message):
    method = message["method"]
    params = message.get("params",{})
    if method=="initialize":
        return dict(protocolVersion=params["protocolVersion"],capabilities={"tools":{}},
                    serverInfo=dict(name="hepta-test-quote",version="1"))
    if method=="ping":
        return {}
    if method=="tools/list":
        return {"tools":[TOOL]}
    if method=="tools/call":
        args = params.get("arguments",{})
        k = args.get("row")
        ok = (params.get("name")=="quote" and set(args)=={"row"} and type(k) is int and 0<=k<len(PRICES))
        text = "quote-units="+str(PRICES[k]) if ok else "unavailable"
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
