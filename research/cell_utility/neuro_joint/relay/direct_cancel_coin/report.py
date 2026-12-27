from .run import HERE
import json


def report(obj):
    print(obj["choice"]["calls"])
    print("price rule buy multi binary example_hits example_worse any_loss guarantee mean example worst_example")
    for tag,group in obj["evaluation"]["panels"].items():
        print(tag,group["accounts"])
        for price,rows in group["prices"].items():
            for method,x in rows.items():
                if tag not in ("all","unseen") and method!="face":
                    continue
                print(price,method,*(x[k] for k in ("buy","multi","binary","hit","sample_worse","possible_loss")),
                      *(round(x[k]/1e12,8) if k in x else "-" for k in
                        ("certificate","expected","sample","min_sample")),x["sample_accounts"])


if __name__=="__main__":
    report(json.loads((HERE/"results.json").read_bytes()))
