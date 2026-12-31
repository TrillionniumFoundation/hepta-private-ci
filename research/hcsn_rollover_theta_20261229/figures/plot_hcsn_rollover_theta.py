"""Four-panel scientific figure from frozen HCSN/theta sources and receipts.

No curves or errors are hand-entered. A and B execute the pinned HX bridge;
C executes the qualified spectral constructor; D reads the preserved held-out
failure from the theta qualification JSON. Existing sources are never changed.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import numpy as np
import scipy
from scipy.special import erfcx
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import LogLocator, NullLocator


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def module_at(name,path,expected):
    if digest(path)!=expected:
        raise ValueError(f'{name} does not match the frozen qualification source')
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module


def main():
    here=Path(__file__).resolve().parent
    default_repo=here.parents[2]
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',type=Path,default=default_repo)
    parser.add_argument('--theta-results',type=Path)
    parser.add_argument('--output',type=Path,default=here/'HCSN_Rollover_Theta_20261229.png')
    parser.add_argument('--dpi',type=int,default=180)
    args=parser.parse_args();repo=args.repo.resolve()
    def artifact_path(path):
        resolved=Path(path).resolve()
        return resolved.relative_to(repo).as_posix() if resolved.is_relative_to(repo) else str(resolved)
    hx_receipt_path=repo/'tools/hcsn/hx_renewal_20261229/RESULTS.local.json'
    readout_receipt_path=repo/'tools/hcsn/hx_readout_20261229/RESULTS.local.json'
    theta_path=args.theta_results or repo/'tools/hcsn/theta_memory_20261229/RESULTS.local.json'
    hx_receipt=json.loads(hx_receipt_path.read_text())
    readout_receipt=json.loads(readout_receipt_path.read_text())
    theta_receipt=json.loads(theta_path.read_text())
    hx_path=repo/'tools/hcsn/hx_renewal_20261229/model.py'
    memory_path=repo/'tools/hcsn/theta_memory_20261229/memory.py'
    hx=module_at('hcsn_figure_frozen_hx',hx_path,hx_receipt['source_sha256']['model.py'])
    memory=module_at('hcsn_figure_frozen_memory',memory_path,theta_receipt['source_sha256']['memory.py'])
    if not hx_receipt['all_checks_passed'] or not readout_receipt['all_checks_passed']:
        raise ValueError('required numerical qualification did not pass')
    theta=np.asarray(readout_receipt['feature_contract']['original_theta'])
    x=np.linspace(hx.X_MIN,hx.X_MAX,361)
    channel=np.array([hx.features(theta,float(value))['channels'] for value in x])
    financial_boundary=float(hx.features(theta,.4)['raw'][0])
    # One saved synthetic qualification sequence, sampled with the true
    # frozen_step map within each held-input interval.
    plan=readout_receipt['fixture']['plans'][0]
    state=np.asarray(plan['initial']);times=[];states=[];rates=[];drive_t=[];drive_x=[]
    elapsed=0.;event_count=0.
    for distance,dt in zip(plan['x'],plan['duration']):
        ch=hx.features(theta,float(distance))['channels']
        drive_t.extend((elapsed,elapsed+dt));drive_x.extend((distance,distance))
        for local in np.linspace(0,float(dt),51):
            sample=hx.frozen_step(state,ch,float(local))
            times.append(elapsed+local);states.append(sample['state'])
            rates.append(float(sample['duration_jacobian'][2]))
        step=hx.frozen_step(state,ch,float(dt));state=step['state']
        event_count+=step['events'];elapsed+=dt
    states=np.asarray(states)
    # rho=1 and tolerance=1e-7 reproduce the 199-mode scalar-kernel profile.
    spectral=memory.from_tolerance(1e-7,rho=1.)
    if spectral.size!=theta_receipt['kernel_baselines']['positive_memory_modes']:
        raise ValueError('spectral mode count differs from the qualification')
    dates=np.logspace(-3,3,401);exact=erfcx(np.sqrt(dates));approx=spectral.kernel(dates)
    kernel_error=float(np.max(np.abs(approx-exact)))
    reference_error=theta_receipt['kernel_baselines']['positive_memory_max_error']
    if abs(kernel_error-reference_error)>2e-14:
        raise ValueError('memory curve no longer reproduces the recorded error')
    edit=theta_receipt['frozen_readout_edit']
    if edit['heldout_quality_gate_passed'] or edit['candidate_admitted']:
        raise ValueError('this figure specifically preserves the recorded rejected candidate')
    values=np.array([edit['baseline_train_sse'],edit['edited_train_sse'],
                     edit['baseline_heldout_sse'],edit['edited_heldout_sse']])
    heldout_ratio=values[3]/values[2]
    blue,teal,orange,purple,red,gray='#1764A0','#138A76','#D17A22','#7656AA','#BD3448','#718093'
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,
                         'axes.labelsize':10.5,'xtick.labelsize':9.5,'ytick.labelsize':9.5,
                         'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#687481',
                         'axes.linewidth':.7,'legend.frameon':False,'savefig.facecolor':'white'})
    fig=plt.figure(figsize=(14,10.2),facecolor='white')
    fig.text(.065,.965,'HCSN rollover and theta memory: numerical audit',fontsize=19,weight='bold',color='#172B3A')
    fig.text(.065,.928,'Frozen operators and synthetic qualification cases; separate components, not an end-to-end performance benchmark.',fontsize=11,color='#536170')
    ax_a=fig.add_axes([.065,.575,.40,.285])
    ax_b_drive=fig.add_axes([.565,.804,.39,.056])
    ax_b=fig.add_axes([.565,.575,.39,.191],sharex=ax_b_drive)
    ax_c=fig.add_axes([.065,.150,.40,.285])
    ax_d=fig.add_axes([.565,.150,.39,.285])
    for ax in (ax_a,ax_b,ax_c,ax_d):
        ax.grid(axis='y',which='major',color='#DEE4E9',linewidth=.65,zorder=0)
        ax.set_axisbelow(True)
    ax_a.set_title('A  Static He-Xiong channels',loc='left',pad=12,fontweight='bold')
    ax_a.plot(x,channel[:,0],color=blue,lw=2.25,label=r'Equity $E/(E+b)$')
    ax_a.plot(x,channel[:,1],color=purple,lw=2.0,ls='--',label=r'Discounted hit $G$')
    ax_a.plot(x,channel[:,2],color=teal,lw=1.8,alpha=.9,label=r'Hit probability $F$')
    ax_a.set(xlim=(0,3),ylim=(-.025,1.035),xlabel=r'Log safety margin $x=\log(V/b)$',ylabel='Normalized channel value')
    ax_a.text(.98,.37,f'Fixed financial boundary\nb = {financial_boundary:.4f}',transform=ax_a.transAxes,
              ha='right',va='center',color='#526171',fontsize=10,bbox=dict(facecolor='white',edgecolor='none',alpha=.9,pad=3))
    ax_a.legend(loc='upper left',bbox_to_anchor=(-.015,-.215),ncol=3,fontsize=9.5,columnspacing=1.4,handlelength=2.1)
    ax_b_drive.set_title('B  Input-driven renewal state and event flow',loc='left',pad=12,fontweight='bold')
    ax_b_drive.plot(drive_t,drive_x,color=gray,lw=1.5)
    ax_b_drive.fill_between(drive_t,drive_x,0,color='#E7EDF2',alpha=.8)
    ax_b_drive.set_ylim(0,1.3);ax_b_drive.set_yticks([0,.6,1.2]);ax_b_drive.tick_params(axis='x',bottom=False,labelbottom=False)
    ax_b_drive.set_ylabel(r'Input $x$',rotation=0,ha='right',va='center',labelpad=8,fontsize=9.5)
    ax_b.plot(times,states[:,0],color=blue,lw=2.1,label=r'Readout $b_n$')
    ax_b.plot(times,states[:,1],color=teal,lw=2.1,label=r'Ready $a$')
    ax_b.plot(times,rates,color=orange,lw=1.9,ls='--',label=r'Expected rate $F a$')
    for edge in np.cumsum(plan['duration'])[:-1]:
        ax_b.axvline(edge,color='#D9E0E6',lw=.65,ls=':',zorder=0)
    ax_b.set(xlim=(0,elapsed),ylim=(-.025,1.025),xlabel='Neural time',ylabel='State / expected event rate')
    ax_b.legend(loc='upper left',bbox_to_anchor=(-.015,-.315),ncol=3,fontsize=9.5,columnspacing=1.7,handlelength=2.1)
    fig.text(.565,.478,r'$b_n$ is a neural readout; it is distinct from the financial boundary $b$.',fontsize=9.3,color='#536170')
    ax_c.set_title('C  Positive spectral approximation of theta memory',loc='left',pad=12,fontweight='bold')
    ax_c.loglog(dates,exact,color='#263544',lw=2.0,label=r'Exact $\mathrm{erfcx}(\sqrt{t})$')
    ax_c.loglog(dates,approx,color=blue,lw=0,marker='o',ms=4.0,mfc='white',mew=1.1,markevery=20,
                label=f'{spectral.size} positive modes')
    ax_c.set(xlim=(1e-3,1e3),ylim=(.012,1.2),xlabel='Memory time t (log scale)',ylabel='Relaxation kernel r(t)')
    ax_c.text(.025,.12,f'Maximum absolute error: {kernel_error:.2e}\nDeclared uniform bound: {spectral.uniform_error_bound:.2e}',
              transform=ax_c.transAxes,color='#536170',fontsize=9.8,bbox=dict(facecolor='white',edgecolor='none',alpha=.94,pad=3))
    ax_c.legend(loc='upper left',bbox_to_anchor=(-.015,-.215),ncol=2,fontsize=9.8,columnspacing=2,handlelength=2.1)
    ax_d.set_title('D  Synthetic theta readout: held-out gate FAILED',loc='left',pad=12,fontweight='bold')
    positions=[0,.7,2.1,2.8]
    ax_d.axvspan(1.65,3.3,color='#FCEDF0',alpha=.8,zorder=0)
    floor=1e-16
    ax_d.bar([positions[0],positions[2]],values[[0,2]]-floor,bottom=floor,width=.43,color=gray,label='Before edit',zorder=2)
    ax_d.bar([positions[1],positions[3]],values[[1,3]]-floor,bottom=floor,width=.43,color=red,label='Candidate',zorder=2)
    ax_d.set_yscale('log');ax_d.set_ylim(floor,10);ax_d.set_xlim(-.55,3.35)
    ax_d.set_xticks([.35,2.45],[f"Fit (n={edit['train_count']})",f"Held-out (n={edit['heldout_count']})"])
    ax_d.set_ylabel('Sum of squared errors (log scale)')
    ax_d.yaxis.set_major_locator(LogLocator(base=10,subs=(1.,),numticks=9));ax_d.yaxis.set_minor_locator(NullLocator())
    for position,value in zip(positions,values):
        ax_d.text(position,value*2.1,f'{value:.2e}',ha='center',va='bottom',fontsize=9.5,color='#263544')
    ax_d.text(.025,.92,f'Held-out SSE increased {heldout_ratio:,.0f}x\nCandidate not admitted',transform=ax_d.transAxes,
              color=red,fontsize=10.7,weight='bold',va='top')
    ax_d.legend(loc='upper left',bbox_to_anchor=(-.015,-.215),ncol=2,fontsize=9.8,columnspacing=2,handlelength=2.1)
    fig.text(.065,.018,'A-B: original HX features and renewal dynamics. C-D: the theta scalar-memory qualification; D retains its failed held-out result.',
             fontsize=9.2,color='#536170')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(args.output,dpi=args.dpi,pil_kwargs={'compress_level':9})
    plt.close(fig)
    if args.output.stat().st_size>=1_000_000:
        raise ValueError('requested PNG size budget exceeded')
    manifest={'figure':artifact_path(args.output),'path_base':'repository_root','dpi':args.dpi,'png_bytes':args.output.stat().st_size,'png_sha256':digest(args.output),
        'plot_source_sha256':digest(Path(__file__)),
        'sources':{artifact_path(path):digest(path) for path in (hx_path,memory_path,hx_receipt_path,readout_receipt_path,theta_path)},
        'financial_theta':theta.tolist(),'financial_boundary':financial_boundary,'selected_saved_plan':0,
        'sequence_duration':elapsed,'sequence_total_expected_events':event_count,
        'memory_modes':spectral.size,'memory_maximum_absolute_error':kernel_error,'memory_uniform_bound':spectral.uniform_error_bound,
        'sse_values':dict(zip(('fit_before','fit_candidate','heldout_before','heldout_candidate'),values.tolist())),
        'heldout_sse_ratio':float(heldout_ratio),'heldout_quality_gate_passed':edit['heldout_quality_gate_passed'],
        'candidate_admitted':edit['candidate_admitted'],'versions':{'numpy':np.__version__,'scipy':scipy.__version__,'matplotlib':matplotlib.__version__},
        'scope':'Scientific illustration of separate qualified components and a synthetic held-out failure, not a performance benchmark.'}
    args.output.with_suffix('.manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))


if __name__=='__main__':
    main()
