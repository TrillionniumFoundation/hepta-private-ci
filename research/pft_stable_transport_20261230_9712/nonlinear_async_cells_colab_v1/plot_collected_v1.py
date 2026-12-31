"""Plot stored exact-audit series; no scientific solver execution."""
from pathlib import Path
import json,hashlib,time,resource
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
start=time.monotonic();cpu=time.process_time()
rows=json.loads((ROOT/'postrun_v1/TRAJECTORY_DATA.json').read_bytes())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
fig,ax=plt.subplots(figsize=(10.6,6.2),layout='constrained')
for key,color,label in [('delay0_grid80','#1565c0','80-bit grid, delay 0'),('delay3_grid80','#d95f02','80-bit grid, delay 3')]:
 r=[v for v in rows if v['run']==key]
 ax.plot([v['event']for v in r],[v['residual_display']for v in r],color=color,lw=2.3,label=label)
 ax.step([v['event']for v in r],[v['residual_bound_display']for v in r],where='post',color=color,lw=1.5,ls='--',alpha=.7,label='Proved bound: '+label.split(', ')[1])
r=[v for v in rows if v['run']=='delay0_grid8_short']
ax.plot([v['event']for v in r],[v['residual_display']for v in r],color='#7b3294',lw=2,marker='o',ms=5,label='8-bit grid: fixed two-event negative control')
ax.axhline(1e-18,color='#303030',ls=':',lw=1.8,label='Requested residual 1e-18')
ax.set(yscale='log',xlabel='Committed scalar update events',ylabel='Exact residual infinity norm (displayed in log scale)',xlim=(-.5,51),ylim=(1e-27,1))
ax.grid(True,which='major',axis='both',alpha=.18)
ax.set_title('Nonlinear asynchronous editing: one frozen quadratic chart',loc='left',weight='bold',pad=15)
ax.text(.99,.97,'q = 1/64\nTwo logical cells / one physical process\nOne Colab execution; no model checkpoint',transform=ax.transAxes,ha='right',va='top',fontsize=10,color='#444444')
ax.legend(loc='center right',fontsize=9,frameon=True,framealpha=.95)
ax.text(2.7,1.2e-4,'Coarse grid fails; its trace ends at event 2',color='#7b3294',fontsize=9)
ax.text(25,1.1e-25,'Both fine-grid runs finish at 5.17e-26',fontsize=9,color='#333333')
outputs=[]
for ext in ['png','pdf']:
 p=ROOT/('PFT_Nonlinear_Async_Convergence_V1.'+ext);fig.savefig(p,dpi=180,facecolor='white')
 b=p.read_bytes();outputs.append(dict(path=p.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
plt.close(fig)
record=dict(schema='hepta.async-cells.plot.v1',solver_calls=0,model_forwards=0,source_series_sha256=hashlib.sha256((ROOT/'postrun_v1/TRAJECTORY_DATA.json').read_bytes()).hexdigest(),outputs=outputs,plot_cpu_seconds=time.process_time()-cpu,plot_wall_seconds=time.monotonic()-start,process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
with (ROOT/'postrun_v1/PLOT_RECEIPT.json').open('x')as f:json.dump(record,f,indent=2)
print(json.dumps(record))
