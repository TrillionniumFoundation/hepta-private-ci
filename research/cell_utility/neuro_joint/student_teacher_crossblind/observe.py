"""Read exactly three lines through the pinned local methods and mask everything else."""
import re
from .cell import TERMS,check
from .population import UNKNOWN


def observe(request,env):
    api,_,plans,_=env
    tools=api()
    tools.db=request.db
    account=tools.get_customer_by_id(request.owner)
    handles=account.line_ids
    check(account.customer_id==request.owner and len(handles)==len(set(handles))==4)
    pattern=re.fullmatch(r"Find all lines using (.+) in the ([a-z]+) queue\.",request.text)
    check(pattern is not None)
    label,cue=pattern.groups()
    [selected]=[plan.plan_id for plan in plans if plan.name==label]
    positions=active=0
    for i in range(3):
        item=tools.get_details_by_id(handles[i])
        check(item.line_id==handles[i] and item.status.value in ("Active","Suspended"))
        positions|=int(item.plan_id==selected)<<i
        active|=int(item.status.value=="Active")<<i
    check(positions.bit_count() in (1,2))
    return bytes([(*TERMS,UNKNOWN).index(cue),positions+8*active]),tuple(handles)
