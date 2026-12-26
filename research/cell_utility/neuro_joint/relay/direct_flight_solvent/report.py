import json
from .run import HERE,ROLES,KEYS,METHODS,EVENTS,LIMITS
from .wire import WIDTH
from .funding import FIELDS


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    print(FIELDS,(*LIMITS,"fixed-layout worst-order requirement"))
    for role in ROLES:
        for key in KEYS:
            for view in ("clock","sizes"):
                for method in METHODS:
                    panel = data[role][key][view][method]
                    pig,dedicated,bank = panel["initial"]
                    for scheme in WIDTH:
                        result = panel[scheme]["fit"]
                        cap = max(result["worst"])
                        print(role,key,view,method,scheme,"funding",result["fixed"],result["worst"],
                              [cap+pig,cap+dedicated,cap+pig+bank],"differences",result["gap"],
                              "old maxima",max(panel[scheme]["old"]["worst"]))
                        if "zero" in result:
                            print("worst witness",result["witness"])
                            for mode in EVENTS:
                                print(mode,"forward",result["zero"][mode+"0"])
                                print(mode,"reverse",result["zero"][mode+"1"])


if __name__=="__main__":
    report()
