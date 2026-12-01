"""Render the drift and period from the measured event-law artifacts."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from event_dynamics import float_field

here=Path(__file__).resolve().parent
data=json.loads((here/"experiment.json").read_text())
uc=data["independent_valuations"]["arb_critical"]
plt.rcParams.update({"svg.fonttype":"none","svg.hashsalt":"hcsn-two-price-fold",
                     "font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,
                     "axes.labelsize":10,"font.size":10})
fig,(a,b)=plt.subplots(1,2,figsize=(9.6,3.6),layout="constrained")
x=np.linspace(0,.65,551)
a.plot(x,[float_field(i) for i in x],c="#155158",lw=2.4,label=r"Price feedback $H(x)$")
for level,label,color in ((uc,r"$u_c$","#9e4f24"),(.62,"Three rest states","#736286")):
    a.axhline(level,c=color,lw=1.3,ls="--",label=label)
for xc,yy in ((.4040690554094795,uc),(.1784804677378122,.6898985617688273)):
    a.scatter(xc,yy,c="#155158",s=30,zorder=3)
a.set(xlabel=r"Log margin $x$",ylabel=r"Input-equivalent price feedback $H(x)$",xlim=(0,.65),
      title="Two turning points on the reset interval")
a.legend(frameon=False,fontsize=9)
d=np.array([o["delta"] for o in data["below_fold"]])
t=np.array([o["period"] for o in data["below_fold"]])
b.loglog(d,t,"o",color="#155158",label="Event period")
b.loglog(d,data["asymptotic"]["period_coefficient"]/np.sqrt(d),"--",c="#9e4f24",
         label=r"$1.08997/\sqrt{u_c-u}$")
b.set(xlabel=r"Distance below onset $u_c-u$",ylabel="Period (model time units)",
      title="Repetitive firing slows at the fold")
b.legend(frameon=False)
fig.savefig(here/"phase_and_period.svg",metadata={"Date":None})
