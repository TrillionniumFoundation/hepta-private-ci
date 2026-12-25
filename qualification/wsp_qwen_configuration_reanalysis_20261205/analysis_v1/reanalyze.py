"""Stream/regrade public author outputs; independently compute paired statistics."""
from fractions import Fraction as F
from pathlib import Path
from collections import Counter, defaultdict
import gzip
import hashlib
import importlib.metadata
import json
import logging
import math
import os
import resource
import signal
import sys
import time
import traceback
import zipfile

sys.dont_write_bytecode = True
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CONDS = ['think35__base','think35__edited','nothink35__base','nothink35__edited','think35t10__base']
ARCHIVE_SHA = '14a7ddc7882661c53824f06fcf796434e1e7fbb9ebc222050f079e87a9d748d1'
SOURCE_SHA = '7c8b8e0e6cb6959b06bfa14bdd49ccb58697ad31937c2a7b69a83f8eaaace085'
CPU_SOFT, CPU_HARD, WALL = 350, 360, 390
DISK_CAP = 128*1024**2

class BudgetExceeded(BaseException):
    pass

def sha(b):
    return hashlib.sha256(b).hexdigest()

def encoded(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb')as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def save(p,x):
    b=encoded(x)
    with p.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':str(p),'bytes':len(b),'sha256':sha(b)}

def cpu_exhausted(*_):
    raise BudgetExceeded('fixed CPU soft limit reached')

class EventLog(logging.Handler):
    def __init__(self,path):
        super().__init__();self.file=path.open('xb');self.count=0;self.timeouts=0;self.total=0;self.current=None
    def emit(self,record):
        msg=record.getMessage();self.count+=1;is_timeout='timeout'in msg.lower()or'timed out'in msg.lower()
        self.timeouts+=is_timeout
        row={'ordinal':self.count,'row':self.current,'logger':record.name,'level':record.levelname,
             'timeout_text_observed':is_timeout,'message':msg[:2048],'message_characters':len(msg),'full_message_sha256':sha(msg.encode())}
        b=encoded(row);self.total+=len(b)
        if self.total>2*1024**2:raise BudgetExceeded('fixed parser-event-log budget exceeded')
        self.file.write(b)
    def finish(self):
        self.file.flush();os.fsync(self.file.fileno());self.file.close()

def manifest_lines(raw):
    out={}
    for line in raw.decode().splitlines():
        if not line or line.startswith('#'):continue
        h,name=line.split(None,1);assert len(h)==64
        assert name not in out;out[name]=h
    return out

def rational_summary(v):
    n=len(v);mu=sum(v,F())/n
    variance=sum(((x-mu)**2 for x in v),F())/(n-1)
    return mu,variance

def paired(v,margin,t_distribution):
    mu,var=rational_summary(v);se=math.sqrt(float(var)/len(v));assert se>0
    d=float(mu);q=float(t_distribution.ppf(.95,len(v)-1));ci=[d-q*se,d+q*se]
    p_a=float(t_distribution.sf((d-margin)/se,len(v)-1))
    p_b=max(float(t_distribution.sf((d+margin)/se,len(v)-1)),float(t_distribution.cdf((d-margin)/se,len(v)-1)))
    p_c=float(t_distribution.cdf((d+margin)/se,len(v)-1))
    reading='a'if ci[0]>margin else'b'if ci[0]>-margin and ci[1]<margin else'c'if ci[1]<-margin else'd'
    assert reading==('a'if p_a<.05 else'b'if p_b<.05 else'c'if p_c<.05 else'd')
    return {'D':d,'mean_exact':str(mu),'sample_variance_exact':str(var),'sd':math.sqrt(float(var)),
            'se':se,'n':len(v),'df':len(v)-1,'margin':margin,'ci90_t':ci,'p_ahead':p_a,'p_tost':p_b,'p_behind':p_c,'reading':reading}

def main():
    start=time.monotonic();cpu=time.process_time();originals={};log=None;compact=None
    result={'schema':'hepta.qwen-config-independent-reanalysis.v1','status':'RUNNING','new_model_generations':0,
            'new_training_steps':0,'new_agent_edits':0,'grader_reused_unchanged':True,'statistics_author_implementation_imported':False,
            'conditions_started':[],'conditions_completed':[],'graded_answers':0,'grade_exceptions':[]}
    signal.signal(signal.SIGXCPU,cpu_exhausted);resource.setrlimit(resource.RLIMIT_CPU,(CPU_SOFT,CPU_HARD))
    def budget():
        if time.monotonic()-start>WALL:raise BudgetExceeded('fixed internal wall deadline reached')
    try:
        planraw=(HERE/'PLAN.json').read_bytes();plan=json.loads(planraw);result['plan_sha256']=sha(planraw)
        assert not (HERE/'RESULT.json').exists()
        for p in plan['inputs']+plan['sources']:
            path=Path(p['path']);assert path.stat().st_size==p['bytes'] and hashfile(path)==p['sha256'],str(path)
            originals[str(path)]=p['sha256']
        package_manifest=json.loads((ROOT/'grader_setup/PACKAGE_MANIFEST.json').read_text())
        for p in package_manifest['files']:
            f=ROOT/'grader_setup'/p['path'];assert f.stat().st_size==p['bytes'] and hashfile(f)==p['sha256']
        assert sum(p.stat().st_size for p in ROOT.rglob('*')if p.is_file())+8*1024**2<=DISK_CAP
        sys.path.insert(0,str(ROOT/'grader_setup/packages'));sys.path.insert(0,str(ROOT/'grader_setup/author'))
        import mathqa as Q
        import numpy as np
        from scipy.stats import t as td
        result['versions']={name:importlib.metadata.version(name)for name in ['math-verify','latex2sympy2_extended','antlr4-python3-runtime','sympy','mpmath','numpy','scipy']}
        for name,want in plan['grading_versions'].items():assert result['versions'][name]==want
        log=EventLog(HERE/'PARSER_EVENTS.jsonl');logging.getLogger().addHandler(log)
        controls=[(r'old \boxed{1} final \boxed{2}','2',True),
                  (r'\boxed{\frac{1}{2}}','0.5',True),(r'\boxed{1}','2',False),('no closed box','2',False)]
        result['dependency_controls']=[bool(Q.is_correct(Q.extract(x)[0],y))==expected for x,y,expected in controls]
        assert all(result['dependency_controls'])
        datazip=ROOT/'capture_v3/wsp-check-outputs-v1.zip';srczip=ROOT/'capture_v3/wsp-check-prereg-v1.0.zip'
        with zipfile.ZipFile(srczip)as z:
            goldraw=z.read('wsp-check-prereg-v1.0/data/math500_test.jsonl')
            assert sha(goldraw)=='35dc41080a3680858b27fa7e0533d2d547825316fc5dafe5d316f4ccc5a06132'
            goldrows=[json.loads(x)for x in goldraw.splitlines()];golds={r['unique_id']:r['answer']for r in goldrows}
            assert len(golds)==len(goldrows)==500
        compact=(HERE/'PER_ANSWER.jsonl').open('xb');compact_h=hashlib.sha256();compact_bytes=0
        scores={};diag={};input_members=[];total_uncompressed=0
        with zipfile.ZipFile(datazip)as z:
            prefix='wsp-check-outputs-v1/';mraw=z.read(prefix+'SHA256SUMS')
            assert sha(mraw)=='519bf72bbd32c9f902100d033d84abc7a0a31980d9a1f2941bf55ec424af1604'
            declared=manifest_lines(mraw)
            for name,pin in declared.items():
                if name.endswith(' (uncompressed)'):continue
                h=hashlib.sha256()
                with z.open(prefix+name)as member:
                    for chunk in iter(lambda:member.read(1024*1024),b''):budget();h.update(chunk)
                assert h.hexdigest()==pin,name
            for cond in CONDS:
                budget();phase_start=time.monotonic();result['conditions_started'].append(cond)
                seen=set();corrects=defaultdict(int);counts=Counter();token_sum=0;raw_hash=hashlib.sha256();raw_size=0
                member='outputs/'+cond+'.jsonl.gz';token_cap=8192 if cond.startswith('nothink') else 32768
                with z.open(prefix+member)as inner,gzip.GzipFile(fileobj=inner)as g:
                    while True:
                        budget();line=g.readline(2*1024**2+1)
                        if not line:break
                        assert len(line)<=2*1024**2 and line.endswith(b'\n')
                        raw_hash.update(line);raw_size+=len(line);total_uncompressed+=len(line)
                        assert total_uncompressed<=1536*1024**2
                        r=json.loads(line);assert set(r)=={'id','sample','answer','text','n_tokens','finish_reason','prefix_chars'}
                        key=(r['id'],r['sample']);assert key not in seen and type(r['sample'])is int and 0<=r['sample']<4
                        assert r['id']in golds and r['answer']==golds[r['id']]
                        assert isinstance(r['text'],str)and type(r['n_tokens'])is int and 0<=r['n_tokens']<=token_cap
                        assert r['finish_reason']in ('stop','length')
                        assert all(k in ('4096','8192','16384')and type(v)is int and 0<=v<=len(r['text'])for k,v in r['prefix_chars'].items())
                        seen.add(key);log.current={'condition':cond,'id':r['id'],'sample':r['sample']}
                        events_before=log.count;timeouts_before=log.timeouts;pred=Q.extract(r['text'])[0]
                        t0=time.monotonic()
                        try:
                            ok=bool(Q.is_correct(pred,r['answer']))
                            gempty=pempty=False
                            if pred is not None:
                                gempty=not bool(Q._parsed(r['answer'],5));pempty=not bool(Q._parsed(pred,5))
                            assert not ok or (pred is not None and not gempty and not pempty)
                        except Exception as error:
                            result['grade_exceptions'].append({**log.current,'error':repr(error)})
                            raise
                        counts['answers']+=1;counts['correct']+=ok;counts[r['finish_reason']]+=1
                        counts['correct_'+r['finish_reason']]+=ok;counts['no_extracted_answer']+=pred is None
                        counts['empty_gold_parse']+=gempty;counts['empty_pred_parse']+=pempty
                        corrects[r['id']]+=ok;token_sum+=r['n_tokens'];result['graded_answers']+=1
                        cr={'condition':cond,'id':r['id'],'sample':r['sample'],'correct':ok,'finish_reason':r['finish_reason'],
                            'n_tokens':r['n_tokens'],'raw_line_sha256':sha(line),'gold_sha256':sha(r['answer'].encode()),
                            'pred_sha256':None if pred is None else sha(pred.encode()),'missing_box':pred is None,
                            'empty_gold_parse':gempty,'empty_pred_parse':pempty,'parser_events':log.count-events_before,
                            'timeout_text_events':log.timeouts-timeouts_before,'grading_seconds':time.monotonic()-t0}
                        cb=encoded(cr);compact_bytes+=len(cb);assert compact_bytes<=8*1024**2
                        compact.write(cb);compact_h.update(cb)
                        if result['graded_answers']%1000==0:
                            compact.flush();os.fsync(compact.fileno())
                            print(json.dumps({'progress_graded':result['graded_answers'],'condition':cond,'wall_seconds':time.monotonic()-start}),flush=True)
                assert seen=={(i,s)for i in golds for s in range(4)} and counts['answers']==2000
                assert raw_hash.hexdigest()==declared['outputs/'+cond+'.jsonl (uncompressed)']
                input_members.append({'condition':cond,'bytes':raw_size,'sha256':raw_hash.hexdigest(),'records':counts['answers']})
                scores[cond]=[corrects[i]for i in sorted(golds)]
                diag[cond]={**dict(counts),'tokens_total':token_sum,'mean_tokens_exact':str(F(token_sum,2000)),
                    'mean_tokens':token_sum/2000,'accuracy_exact':str(F(counts['correct'],2000)),
                    'accuracy':counts['correct']/2000,'seconds':time.monotonic()-phase_start}
                result['conditions_completed'].append(cond)
            compact.flush();os.fsync(compact.fileno());compact.close();compact=None
            result['compact_answers']={'bytes':compact_bytes,'sha256':compact_h.hexdigest()}
            result['input_member_readback']=input_members;result['diagnostics']=diag
            ids=sorted(golds);values=[[F(x,4)for x in scores[c]]for c in CONDS]
            d1=[a-b for a,b in zip(values[1],values[2])];d2=[a-b for a,b in zip(values[3],values[2])]
            interaction=[b-a-d+c for a,b,c,d in zip(*values[:4])]
            primary=paired(d1,.05,td);secondary=paired(d2,.05,td)
            im,iv=rational_summary(interaction);ise=math.sqrt(float(iv)/500);iq=float(td.ppf(.975,499))
            recovery=(sum(values[2])-sum(values[0]))/(sum(values[1])-sum(values[0]))
            arr=np.array([scores[c]for c in CONDS],dtype=np.int16).T;rng=np.random.default_rng(20261105)
            boot=np.empty((10000,9),dtype=np.float64);bad_recovery=0
            for b in range(10000):
                if b%100==0:budget()
                ix=rng.integers(0,500,500);means=arr[ix].sum(axis=0)/(500*4)
                den=means[1]-means[0];br=(means[2]-means[0])/den if den!=0 else np.nan
                bad_recovery+=not np.isfinite(br)
                boot[b]=[*means,means[1]-means[2],means[3]-means[2],br,means[1]-means[0]-means[3]+means[2]]
            def ci(column):
                a=boot[:,column];a=a[np.isfinite(a)];assert len(a)>0
                return [float(x)for x in np.percentile(a,[2.5,97.5])]
            primary['ci95_boot']=ci(5);secondary['ci95_boot']=ci(6)
            accuracy={c:diag[c]['accuracy']for c in CONDS}
            result['statistics']={'accuracy':accuracy,'primary':primary,'secondary':secondary,
                'recovery':{'share_exact':str(recovery),'share':float(recovery),'ci95_boot':ci(7),'nonfinite_bootstrap_count':bad_recovery},
                'interaction':{'estimate_exact':str(im),'estimate':float(im),'ci95_t':[float(im)-iq*ise,float(im)+iq*ise],'ci95_boot':ci(8)},
                'margin_sensitivity':{str(m):{'primary':paired(d1,m,td)['reading'],'secondary':paired(d2,m,td)['reading']}for m in [.025,.05,.075,.10]},
                'reproduction':{c:{'authors':a,'ours':accuracy[c],'diff':accuracy[c]-a,'reproduced':abs(accuracy[c]-a)<=.05,'ci95_boot':ci(k)}for k,c,a in [(0,CONDS[0],.079),(1,CONDS[1],.481)]},
                'length_ratio_c2_over_c3_exact':str(F(diag[CONDS[1]]['tokens_total'],diag[CONDS[2]]['tokens_total'])),
                'length_ratio_c2_over_c3':diag[CONDS[1]]['tokens_total']/diag[CONDS[2]]['tokens_total'],
                'e1_exploratory_vs_base_thinking':paired([a-b for a,b in zip(values[4],values[0])],.05,td)}
            save(HERE/'PER_PROBLEM.json',{'ids':ids,'correct_out_of_four':scores,'scores_denominator':4})
            authored=json.loads(z.read(prefix+'results/analysis_registered_20261107.json'))
            post=json.loads(z.read(prefix+'results/posthoc_20261107.json'))
            matches=[]
            def compare(label,actual,expected):
                if isinstance(expected,list):
                    assert len(actual)==len(expected)
                    for i,(a,e)in enumerate(zip(actual,expected)):compare(label+'/'+str(i),a,e)
                else:
                    same=actual==expected if isinstance(expected,str)else abs(float(actual)-float(expected))<=1e-10
                    matches.append({'metric':label,'ours':actual,'author':expected,'matches_tolerance_1e-10':same})
            for c in CONDS[:4]:compare('accuracy/'+c,accuracy[c],authored['accuracy'][c])
            for name,our,key in [('primary',primary,'primary_D1_c2_minus_c3'),('secondary',secondary,'secondary_D2_c4_minus_c3')]:
                for k in ['D','sd','se','df','n','margin','p_ahead','p_tost','p_behind','reading','ci90_t','ci95_boot']:compare(name+'/'+k,our[k],authored[key][k])
            compare('recovery/share',float(recovery),authored['recovery_share']['share']);compare('recovery/ci95_boot',ci(7),authored['recovery_share']['ci95_boot'])
            for k in ['estimate','ci95_t','ci95_boot']:compare('interaction/'+k,result['statistics']['interaction'][k],post['interaction'][k])
            compare('length_ratio',result['statistics']['length_ratio_c2_over_c3'],post['length_ratio_c2_over_c3'])
            for k,c in zip(['c1','c2','c3','c4','E1'],CONDS):
                for ours,key in [(diag[c]['accuracy'],'acc_overall'),(diag[c]['stop']/2000,'finished_share'),(diag[c]['mean_tokens'],'mean_tokens'),(diag[c]['correct_stop']/diag[c]['stop'],'acc_finished'),(diag[c]['correct_length']/diag[c]['length'],'acc_cut')]:compare('completion/'+k+'/'+key,ours,post['completion'][k][key])
            result['author_comparisons']=matches
            result['author_comparison_mismatches']=sum(not m['matches_tolerance_1e-10']for m in matches)
            result['status']='PASS_COMPLETE_REGRADING_AND_INDEPENDENT_STATISTICS'if result['author_comparison_mismatches']==0 else'COMPLETE_WITH_REPORTED_DIFFERENCES'
    except BaseException as error:
        result.update(status='INCOMPLETE_OR_FAILED',error=repr(error),traceback=traceback.format_exc())
    finally:
        if compact is not None:compact.flush();os.fsync(compact.fileno());compact.close()
        if log is not None:
            logging.getLogger().removeHandler(log);log.finish()
            result['parser_log_events']=log.count;result['timeout_text_events']=log.timeouts
        result['input_hashes_unchanged']=all(hashfile(Path(p))==h for p,h in originals.items())
        if not result['input_hashes_unchanged']:result['status']='FAILED_INPUT_MUTATION'
        result.update(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            graded_records_are_regraded_existing_outputs=True,new_gpu_inference=False,
            shorter_prefix_and_tokenizer_loop_checks_recomputed=False)
        result['scope_bytes_before_result']=sum(p.stat().st_size for p in ROOT.rglob('*')if p.is_file())
        if result['scope_bytes_before_result']+len(encoded(result))>DISK_CAP:result['status']='FAILED_SCOPE_DISK_CAP'
        receipt=save(HERE/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'receipt':receipt,'graded_answers':result['graded_answers'],
            'wall_seconds':result['wall_seconds'],'cpu_seconds':result['cpu_seconds'],
            'mismatches':result.get('author_comparison_mismatches'),'error':result.get('error')}),flush=True)
    return 0 if result['status'].startswith('PASS')else 1

if __name__=='__main__':
    raise SystemExit(main())
