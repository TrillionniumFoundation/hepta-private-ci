"""Single service role, local JSON lines over inherited pipes, no listeners."""
import json
from pathlib import Path
import sys
from chain import HERE,Refusal,require


def main():
    role = sys.argv[1]
    base = Path.cwd().resolve()
    require(role in ('A','B') and base.name==role and base.parent.parent==HERE
            and base.parent.name.startswith('private-'),'sandbox')
    if role=='A':
        from local import State
        service = State(base)
    else:
        from authority import Witness
        service = Witness(base)
    print(json.dumps(dict(ready=role)),flush=True)
    for raw in sys.stdin:
        try:
            response = service.handle(json.loads(raw))
        except Refusal as exc:
            response = dict(error=exc.code)
        print(json.dumps(response,separators=(',',':')),flush=True)


if __name__=='__main__':
    main()
