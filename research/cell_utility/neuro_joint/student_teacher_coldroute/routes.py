"""Cold invocation schedules derived from the two exposed orders only."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_crossdelayedvotes.validate_prices import load,valid,SIZES,N,CODES

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"student_teacher_crossdelayedvotes"
# For byte or label fees the score is (raw*den - count*num)/den.
# (topic, exact, price column, num, den, statistic, threshold, left, right)
CASES={
    "mms":("mms_issue",False,2,0,1,"short",1,5035,843),
    "mms12":("mms_issue",True,2,0,1,"short",1,5035,5079),
    "mobile12":("mobile_data_issue",True,7,5,356,"count",117,4935,4801),
    "service":("service_issue",False,2,37,95,"long",1,2543,3153)
}
BENCHMARK=("single","double","fixed_1","fixed_2","basic_1","basic_2","silent")
PERMITS=("candidate","single","double","left","right","flipped","fixed_1","fixed_2","fixed_3",
         "basic_1","basic_2","basic_3","silent")


def encode(value):
    return (json.dumps(value,separators=(",",":"),sort_keys=True)+"\n").encode()


def fit():
    calls=(OLD/"actions.json").read_bytes()
    prior=json.loads((OLD/"scores.json").read_bytes())
    valid(sha256(calls).hexdigest()==prior["source"])
    routes={}
    for case,(domain,exact,col,num,den,tag,limit,left,right) in CASES.items():
        values=load(domain,json.loads(calls),prior)
        gains=values[:,:,0]*den-num*values[:,:,col]
        arms={"candidate":[left,right],"left":[left],"right":[right],
              "flipped":[right,left],"silent":[]}
        for count in (1,2,3):
            choices=[i for i in range(N) if sum(k>0 for k in SIZES[i//12])==count
                     and (not exact or sum(SIZES[i//12])==12)]
            def pair(options):
                return [max(options,key=lambda i:d[i]) for d in gains]
            arms[f"fixed_{count}"]=[max(choices,key=lambda i:min(gains[:,i]))]
            arms[f"basic_{count}"]=pair([i for i in choices if i%12<4])
            if count!=3:
                arms[("single","double")[count-1]]=pair(choices)
            else:
                for j,i in enumerate((left,right)):
                    valid(i in choices and gains[j,i]==max(gains[j,choices]))
        valid(set(arms)==set(PERMITS))
        routes[case]=arms
    return dict(routes=routes,cases=CASES,benchmark=BENCHMARK,archive=prior["source"])


if __name__=="__main__":
    target=Path(sys.argv[1])
    with target.open("xb") as f:
        f.write(encode(fit()))
    print(sha256(target.read_bytes()).hexdigest())
