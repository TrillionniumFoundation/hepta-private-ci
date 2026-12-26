import json
from .run import HERE,ROLES,KEYS,METHODS
from .circuit import FIELDS


def totals(rows):
    return [sum(col) for col in zip(*rows,strict=True)]


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    print(FIELDS)
    for part in ("fit","old"):
        records = []
        for role in ROLES:
            for key in KEYS:
                for view in ("clock","sizes"):
                    for method in METHODS:
                        value = data[role][key][view][method][part]["count"]
                        print(part,role,key,view,method,value)
                        records.append(value)
        print("pooled test invocations",part,totals(records))


if __name__=="__main__":
    report()
