from hashlib import sha256
from .run import HERE,lock,check,json


def read():
    summary = json.loads((HERE/"results.json").read_bytes())
    sealed = (HERE/"selection.json").read_bytes()
    check(summary["selection"]==sha256(sealed).hexdigest(),"decisions")
    train = json.loads(sealed)
    check(train["source"]==summary["source"]==lock(),"sources")
    return train["domains"],summary["domains"]


if __name__=="__main__":
    train,summary = read()
    for d,v in summary.items():
        print(d,train[d]["order"],train[d]["stats"]["held"]["counts"])
        for name,cohort in v.items():
            print(name,cohort["totals"],cohort["success"])
            print(name,cohort["brier"],cohort["task_comparison"]["state_normal"])
        for k,m in train[d]["models"].items():
            print(k,m["shared_dense_products"],m["operations"],m["descent"])
