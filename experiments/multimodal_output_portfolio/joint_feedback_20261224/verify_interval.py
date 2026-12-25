"""Verify conserved totals, endpoint identities and nested protection from public tables."""
from verify_tower import read,sources,close,require


def verify():
    for phase in ("training","evaluation"):
        d=read("interval-"+phase+".json")
        sources(d)
        prev=read("sure-edit-"+phase+".json")
        metrics=("hard_fixed","hard_budget","hard_direct")
        require(d["phase"]==phase and d["n"]==8 and d["leaves"]==584 and d["radii"]==[0,2,8,32,128,255])
        for mode in ("edit","signal"):
            last=None
            for r in d["radii"]:
                row=d["rows"][mode+str(r)]
                for i,h in enumerate(row["credit"]):
                    twin=d["rows"]["signal"+str(r)]["credit"][i]
                    require(0<=h["spent"]<=h["credit"] and h["n"]==136 and h["copy"]<=h["credit"]
                            and 0<=h["moved"]<=h["funded"]<=136 and 0<=h["unsafe"]<=136 and
                            (136-h["partial"])*(1<<24)<=h["share"]<=136*(1<<24)-h["partial"])
                    for k in ("credit","copy","unsafe","funded"):
                        require(h[k]==twin[k])
                    if last:
                        u=last["credit"][i]
                        for k in ("copy","credit","funded","spent","share","moved"):
                            require(h[k]<=u[k])
                        require(h["unsafe"]>=u["unsafe"] and h["partial"]>=u["partial"])
                    if r==0:
                        old=prev["counts"][mode][i]
                        require(h["credit"]==h["copy"] and h["unsafe"]==0 and h["share"]==old["units"]
                                and h["moved"]==old["moved"] and h["partial"]==old["partial"])
                    if r==255:
                        require(h["credit"]==0 and h["moved"]==0)
                require(min(row["limit"])>=0 and abs(row["quality"][0])<2.e-12 and min(row["quality"])>=-2.e-12)
                for j,k in enumerate(metrics):
                    close(row["ce"][j]-prev["summaries"]["base"][k]["ce"],row["gains"][j])
                    require(row["limit"][j==2]<=row["worst"][j]+2.e-12<=row["gains"][j]+4.e-12)
                    if r in (0,255):
                        ref=mode+"_sure" if r==0 else "base"
                        close(row["ce"][j],prev["summaries"][ref][k]["ce"])
                last=row
        print(phase,"interval endpoints and budget curves verified")


if __name__=="__main__":
    verify()
