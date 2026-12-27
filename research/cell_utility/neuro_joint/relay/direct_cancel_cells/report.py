from fractions import Fraction as F
from .run import HERE
from .model import POLICIES
import json


def report(obj):
    print(obj["training"]["table_bytes"])
    print(obj["choice"]["costs"],obj["evaluation"]["audit"])
    for budget,gr in obj["evaluation"]["metrics"].items():
        print(budget,"hits false_confirm mean_loss account_accuracy account_loss paired wins/ties/losses")
        for name in POLICIES:
            p = gr["all"]["rules"][name]
            print(name,p["hits"],p["false_confirm"],
                  *(round(float(F(p[k])),6) for k in ("mean_loss","account_accuracy","account_loss")),p["pairs"])
        for tag,obs in gr.items():
            if tag.startswith("pair/"):
                print(tag,obs["tasks"],[(m,obs["rules"][m]["hits"],round(float(F(obs["rules"][m]["mean_loss"])),5))
                      for m in ("calendar","period","date","split","swap")])


if __name__=="__main__":
    report(json.loads((HERE/"results.json").read_bytes()))
