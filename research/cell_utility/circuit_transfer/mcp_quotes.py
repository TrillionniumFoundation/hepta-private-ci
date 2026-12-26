"""Two local read-only tools over the pinned simulation. No access to training state."""
import json
from pathlib import Path
import sys

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel,ConfigDict

from flight_env import Environment
from teachers import require


class Quote(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    price:int|None


def public_request(airports,origin,destination,date):
    require(all(type(s) is str for s in (origin,destination,date)) and
            origin in airports and destination in airports and origin!=destination and
            date in {"2024-05-%02d"%i for i in range(1,31)},"unsupported public request")
    return origin,destination,date,"economy",1


def serve(folder,audit):
    env=Environment(folder)
    service=FastMCP("public-fares",log_level="ERROR")
    read=ToolAnnotations(readOnlyHint=True,idempotentHint=True,openWorldHint=False,destructiveHint=False)

    @service.tool(annotations=read)
    def search_direct_flight(origin:str,destination:str,date:str)->Quote:
        """Return a simulated nonstop price for one economy seat, or null."""
        q=public_request(env.airports,origin,destination,date)
        return Quote(price=env.direct(q)[1])

    @service.tool(annotations=read)
    def search_onestop_flight(origin:str,destination:str,date:str)->Quote:
        """Return a simulated one-stop price for one economy seat, or null."""
        q=public_request(env.airports,origin,destination,date)
        return Quote(price=env.connection(q))

    service.run(transport="stdio")
    env.unchanged()
    with audit.open("x",encoding="utf-8") as log:
        json.dump(dict(method_calls=env.calls,unchanged=True),log,sort_keys=True)


if __name__=="__main__":
    serve(*map(Path,sys.argv[1:]))
