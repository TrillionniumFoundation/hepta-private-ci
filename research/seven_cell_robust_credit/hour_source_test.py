"""No network. Missing, repeated, out-of-range and present zero values."""
import json
from itertools import chain

from hour_source import FIELDS,parse,period,query,sample,tasks
from scale_audit import check


def run():
    parts = ["AB",*("C"+str(n) for n in range(6))]
    queries = set()
    n = 0
    negatives = 0
    for job in chain.from_iterable(map(tasks,parts)):
        site,year,phase = job
        url = query(*job)
        check(url not in queries)
        queries.add(url)
        day,_ = period(year,phase)
        header = (",".join(FIELDS[site])+"\n").encode()
        rows = b""
        for stamp,raw in [("01T00","0"),("01T01","4"),("01T01","4"),("01T02",""),
                          ("01T03","2.8"),("01T04","-1"),("01T05","1000001"),("08T00","1.000"),
                          ("08T01","0"),("08T02","6"),("09T06","1000000")]:
            rows += f"{str(day)[:8]}{stamp}:00:00.000,{raw}\n".encode()
        groups,rep = parse(header+rows,*job)
        check(rep["rows"]==11 and rep["valid"]==5 and rep["invalid"]==4 and rep["duplicates"]==2)
        check(sum(map(len,groups))==1 and sum(groups,[])[0][1:]==(0,1))
        check(sample(groups,phase) is None)
        check(parse(header,*job)[1]["rows"]==0)
        for invalid in [rows,header+rows.replace(b"T00:00",b"T00:15"),
                        header+rows.replace(b"T00:00:00.000,",b"T00:00:00.000Z,")]:
            try:
                parse(invalid,*job)
            except Exception:
                negatives += 1
            else:
                raise AssertionError("accepted invalid page")
        n += 1
    check(n==159 and negatives==477)
    groups = [list(range(15))]*8
    check(sample(groups,"A")==[[2,7,12]]*8 and sample(groups,"B")==[[1,4,7,10,13]]*8)
    check(sample(groups,"C")==[[7]]*8)
    return dict(queries=n,invalid=negatives,downloaded=0)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
