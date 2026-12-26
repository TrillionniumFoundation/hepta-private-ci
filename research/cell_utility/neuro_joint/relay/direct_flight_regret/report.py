from fractions import Fraction as F
import json
from .run import HERE,ROLES,KEYS
from .eval import METHODS


def economic(rows,part,route):
    gain,*details,sync = rows[route]
    notice,dedicated,fresh,bank,n,paths = map(F,sync)
    times = 16 if part=="fit" else 1
    total = tuple(map(F,gain))
    base = tuple(map(F,rows["double"][0]))
    margin = min(a-b for a,b in zip(total,base,strict=True))
    need = margin-times*notice
    return dict(conditional=total,advantage=margin,notice=notice*times,
                selected=fresh*times,bank=bank,guaranteed=min(total),
                after_notice=need,after_dedicated=margin-times*dedicated,
                after_selected=margin-times*fresh,after_bank=need-bank,
                repeats=1+int(bank//need) if need>0 else None)


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    print(data["laws"],data["fields"],data["sync"])
    for role in ROLES:
        for key in KEYS:
            for view in ("clock","sizes"):
                for cut,row in data[role][key][view].items():
                    print(role,key,view,cut,row["certificate"])
                    for part in ("fit","held","old"):
                        for method in METHODS:
                            print(part,method,economic(row[part],part,method),
                                  row[part][method])


if __name__=="__main__":
    report()
