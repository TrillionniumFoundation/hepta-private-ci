"""A supplementary observation is unavailable. Require the live binding to fail before scoring it."""
from contextlib import redirect_stderr
import json
import os
from pathlib import Path
import sys
import tempfile

from sharp_live import Kernel,Live,Reviewer,check,digest,exercise,load,mapped


def test(crate,package,kernel,folder):
    note,visible = load(folder)
    api = Kernel(kernel)
    owned = []
    try:
        ops = mapped(package,owned)
        reviewer = Reviewer(folder,0,0)
        judge = Live(api,reviewer,visible[0],note["pairs"][0],ops,False)
        code = 0
        try:
            with tempfile.TemporaryFile("w+") as log,redirect_stderr(log):
                try:
                    exercise(crate,judge,(0,0))
                except ValueError as e:
                    detail = e.args[0]
                    check(type(detail) is tuple and len(detail)==4 and detail[0]==(0,0),"failure location")
                    code = detail[1]
                log.seek(0)
                raw = log.read()
                check("1 failed" in raw or "1 test failed" in raw,"test must actually run")
        finally:
            reviewer.close()
        check(code>0 and judge.errors==[(judge.used,"MissingReview")],"expected failure")
        check(judge.report is None and judge.pending is None and len(judge.values)==judge.slot,"unsettled")
        check(judge.events[-1][0]=="case" and judge.events[-1][1][0]==1,"last message is commit")
        check(judge.total["scored"]==judge.total["acknowledged"] and not reviewer.total["supplement"],
              "never scored without missing review")
        return dict(observer="MissingReview",refused_slot=judge.slot,completed_slots=len(judge.values),
                    counts=judge.total,queries=reviewer.total,failed_test=True,returned_score=False,
                    current_slot_ack=False,source=digest(Path(__file__)))
    finally:
        api.close()
        while owned:
            os.close(owned.pop())


if __name__=="__main__":
    paths = list(map(Path,sys.argv[1:]))
    print(json.dumps(test(*paths),sort_keys=True,indent=2))
