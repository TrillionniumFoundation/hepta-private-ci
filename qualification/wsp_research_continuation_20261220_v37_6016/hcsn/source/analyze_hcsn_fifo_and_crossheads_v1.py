"""Resolve saved FIFO mismatches and the two missing fixed-feature head cells.
No body/state/label generation; original model bytes are never modified.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib, json, math, os, resource, signal, struct, sys, time, traceback

ROOT=Path('/tmp/wsp601614-hcsn-source-trace-review-20261220-v1')
KEY='wsp601614-hcsn-fifo-crosshead-saved-analysis-20261220-v1'

def need(ok,message):
    if not ok: raise ValueError(message)

def sha(raw): return hashlib.sha256(raw).hexdigest()
def js(value): return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def f64(word):
    v=struct.unpack('<d',struct.pack('<Q',word))[0]
    need(math.isfinite(v),'finite saved value');return v
def rat(q): return {'numerator':str(q.numerator),'denominator':str(q.denominator),'approximation':float(q)}
def publish(name,raw):
    with (ROOT/'crosshead_analysis'/name).open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())

def main():
    cpu0,wall0=time.process_time(),time.monotonic()
    for key,value in ((resource.RLIMIT_CPU,(10,12)),(resource.RLIMIT_AS,(256<<20,256<<20)),
                      (resource.RLIMIT_FSIZE,(1<<20,1<<20)),(resource.RLIMIT_NOFILE,(32,32)),
                      (resource.RLIMIT_CORE,(0,0))): resource.setrlimit(key,value)
    signal.alarm(15)
    need(sys.flags.isolated and len(sys.argv)==1,'one isolated saved-data invocation')
    p_raw=(ROOT/'CROSSHEAD_PROTOCOL.json').read_bytes();p=json.loads(p_raw)
    need(p['key']==KEY and p['source_sha256']==sha(Path(__file__).read_bytes()),'original source')
    raw={}
    for item in p['inputs']:
        b=Path(item['path']).read_bytes()
        need(len(b)==item['bytes'] and sha(b)==item['sha256'],'whole original input')
        raw[item['name']]=b
    (ROOT/'crosshead_analysis').mkdir(mode=0o700,exist_ok=False)
    publish('CLAIM.json',js({'key':KEY,'protocol_sha256':sha(p_raw)}))
    result={'key':KEY,'completed':False,'protocol_sha256':sha(p_raw)}
    try:
        previous=json.loads(raw['previous_result'])
        need(previous['completed'] and previous['all_original_inputs_unchanged'],'completed previous analysis')
        fifo=[];features=[];models=[]
        for name in ('trained_raw','trained_anchored_folded'):
            b=raw[name+'.golden'];need(len(b)==290144 and b[:8]==b'HCSNQT01','original trace')
            need(struct.unpack_from('>2I',b,8)==(1,80),'original80 ticks')
            rows=[struct.unpack_from('<448Q',b,3216+t*3584) for t in range(80)]
            mismatches=[];equal=0
            for t in range(1,80):
                for c in range(8):
                    for j in range(7):
                        actual,expected=rows[t][368+8*c+j],rows[t-1][368+8*c+j+1]
                        if actual==expected:
                            equal+=1;continue
                        av,ev=f64(actual),f64(expected)
                        need(av>=0 and ev>=0,'nonnegative saved FIFO words for direct ULP ordering')
                        mismatches.append({'tick':t,'cell':c,'destination_slot':j,'actual_word':actual,
                            'previous_source_word':expected,'actual':av,'previous_source':ev,
                            'absolute_difference':abs(av-ev),'word_distance':abs(actual-expected),
                            'numeric_equal':av==ev})
            prior=next(x for x in previous['QVI_traces'] if x['name']==name)
            need(equal==prior['saved_FIFO_pairs_equal'] and equal+len(mismatches)==4424,'same prior mismatch count')
            fifo.append({'name':name,'comparisons':4424,'equal_words':equal,'mismatch_count':len(mismatches),
                         'maximum_absolute_difference':max(x['absolute_difference'] for x in mismatches),
                         'maximum_word_distance':max(x['word_distance'] for x in mismatches),'all_mismatches':mismatches})
            h=struct.unpack_from('<8d',b,len(b)-26*8)
            need(list(h)==prior['saved_features'],'same frozen feature row')
            features.append(tuple(F(x) for x in h)+(F(1),))
            mb=raw[name+'.hcsnq'];need(len(mb)==1526 and mb[:8]==b'HCSNQ001','same checkpoint')
            values=struct.unpack_from('<166d',mb,198)
            models.append(values)
        cross=[]
        for hi,wi in ((0,1),(1,0)):
            h=features[hi];w=models[wi];scores=[]
            for j in range(10):
                value=w[156+j]
                for k in range(8):value+=float(h[k])*w[76+k*10+j]
                scores.append(value)
            order=sorted(range(10),key=lambda j:(-scores[j],j))
            cross.append({'feature_model':hi,'readout_model':wi,'sequential_F64_logits':scores,
                          'argmax':order[0],'top_two_margin':scores[order[0]]-scores[order[1]],
                          'body_forward_run':False,'new_accuracy_measured':False})
        decomposed=[]
        for j in range(10):
            w0=tuple(F(models[0][76+k*10+j]) for k in range(8))+(F(models[0][156+j]),)
            w1=tuple(F(models[1][76+k*10+j]) for k in range(8))+(F(models[1][156+j]),)
            h0,h1=features
            head=sum(((b-a)*(x+y)/2 for a,b,x,y in zip(w0,w1,h0,h1)),F(0))
            feature=sum(((a+b)*(y-x)/2 for a,b,x,y in zip(w0,w1,h0,h1)),F(0))
            total=sum((b*y-a*x for a,b,x,y in zip(w0,w1,h0,h1)),F(0))
            need(head+feature==total,'exact symmetric two-factor identity')
            decomposed.append({'output':j,'head_contribution':rat(head),'feature_contribution':rat(feature),
                               'total_score_change':rat(total),'identity_residual':rat(head+feature-total)})
        result.update({'completed':True,'FIFO':fifo,'new_cross_head_cells':cross,
                       'exact_symmetric_decomposition':decomposed,'counts':{
                         'saved_FIFO_pairs_diagnosed':8848,'new_cross_saved_feature_head_replays':2,
                         'exact_decomposition_equalities':10,'new_diagonal_F64_head_replays':0,
                         'new_body_steps':0,'new_labels':0,'training_steps':0,'new_checkpoints':0},
                       'interpretation':'Descriptive actual saved-feature interventions; no class labels, native full-forward parity, NDU or unseen quality inferred'})
        for item in p['inputs']:
            b=Path(item['path']).read_bytes();need(len(b)==item['bytes'] and sha(b)==item['sha256'],'unchanged original input')
    except BaseException as e:
        result['completed']=False;result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    result.update({'analysis_CPU_seconds':time.process_time()-cpu0,'analysis_wall_seconds':time.monotonic()-wall0,
                   'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    publish('RESULT.json',js(result));signal.alarm(0)
    print(json.dumps({k:result[k] for k in ('key','completed','analysis_CPU_seconds','analysis_wall_seconds')}))
    return 0 if result['completed'] else 2

if __name__=='__main__':raise SystemExit(main())
