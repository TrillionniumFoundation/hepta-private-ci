"""Blind custody and resource reconciliation. Does not read observations or score tasks."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import struct

HERE = Path(__file__).resolve().parent
INDEX = 'eb622f2702000c972d06604fe8ccda6a8f2bb2562c7b56d00c386184554a08b6'
CONTROLS = ('current','best_single','mean_merge','pooled')
BASE = ('candidate',) + CONTROLS
STATES = ('completed','exit','timeout','aborted','missing')
LIMIT = (1 << 63) - 1
OUT = dict(decision='NO_UPDATE', prospective_accepted=False,independent_accepted=False,
           model_or_score_read=False,production_activation=False,adoption_authorized=False)

def need(ok,why):
    if not ok:
        raise ValueError(why)

def fields(obj,names):
    need(type(obj) is dict and obj.keys()==set(names.split()),'CLOSED_FIELDS')

def oid(value):
    need(type(value) is str and re.fullmatch('[a-f0-9]{64}',value) and int(value,16),'OPAQUE_ID')
    return value

def num(x,lo=1,hi=LIMIT):
    need(type(x) is int and lo<=x<=hi,'INTEGER_RANGE')
    return x

def unique(pairs):
    d=dict(pairs)
    need(len(pairs)==len(d),'DUPLICATE_KEY')
    return d

def load(path,pin):
    file=Path(path)
    need(file.is_file() and not file.is_symlink() and file.stat().st_size<=96*1024**2,'FILE')
    raw=file.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==oid(pin),'FILE_PIN')
    return json.loads(raw,object_pairs_hook=unique)

def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()

def window_id(w):
    # Chain contract_wire.H over the exact public declaration.
    tag=b'model-operations-exposure-window-v2'
    data=canonical(w)
    return hashlib.sha256(b'TRNM-PON1\0'+struct.pack('<H',len(tag))+tag+
                          struct.pack('<I',len(data))+data).hexdigest()

def vec(xs,maxlen,lo=0):
    need(type(xs) is list and lo<=len(xs)<=maxlen,'LENGTH')
    return xs

def opaque_set(xs):
    out=[oid(x) for x in vec(xs,131072)]
    need(out==sorted(set(out)),'SET_ORDER')
    return set(out)

def triples(xs,limit):
    # Unchanged column order of step33 b05-pair-metadata-1.
    rows={}
    contents=set()
    for row in vec(xs,limit,1):
        i,g,c=map(oid,vec(row,3,3))
        need(i not in rows and c not in contents,'DUPLICATE_TASK_OR_CONTENT')
        rows[i]=(g,c)
        contents.add(c)
    return rows

def statuses(counts,assigned):
    need(set(counts)<=set(STATES),'EXECUTION_STATE')
    need(sum(num(n,0) for n in counts.values())==num(assigned),'DENOMINATOR')
    return dict(assigned=assigned,noncompletion=assigned-counts.get('completed',0),
                states={s:counts.get(s,0) for s in STATES})

def cost(value):
    return [num(n,0) for n in vec(value,3,3)]

def plus(a,b):
    return [num(x+y,0) for x,y in zip(a,b,strict=True)]

def fits(actual,cap):
    return all(a<=b for a,b in zip(actual,cap,strict=True))

def independent(used,ids,why):
    need(used.isdisjoint(ids),why)

def binding(ordinal,head,context,w,prereg):
    fields(w,'schema scope context ordinal previous preregistration run_plan')
    need(w['schema']=='pon-model-exposure-window-v2' and
         w['scope']=='reported-disclosure-continuity-no-independent-acceptance','WINDOW_FORMAT')
    need(oid(w['previous'])==head and oid(w['context'])==context and
         num(w['ordinal'],1,64)==ordinal and oid(w['preregistration'])==prereg,'EXPOSURE_LINK')
    oid(w['run_plan'])
    return window_id(w)

def generation(row,decl,artifacts):
    # Match Chain verify_prospective_generation_chain's metadata fields only.
    fields(row,'window run_plan predecessor_model candidate_model adopted_model decision consumer_receipt')
    need(oid(row['window'])==window_id(decl) and oid(row['run_plan'])==decl['run_plan'],'WINDOW_ID')
    need(oid(row['predecessor_model'])==artifacts['current'] and
         oid(row['candidate_model'])==artifacts['candidate'],'GENERATION_MODELS')
    oid(row['consumer_receipt'])
    need(row['decision'] in ('adopted','no_update'),'DECISION')
    retained=artifacts['candidate' if row['decision']=='adopted' else 'current']
    need(oid(row['adopted_model'])==retained,'RETAINED_PARENT')
    return retained

class Audit:
    def __init__(self,p):
        fields(p,'schema context head ordinal observed_us owner_history_pin parent prior_exposure prior_prompts '
                 'prior_training_groups retention source_rule role_policy budget_contract budget extra_controls history_status')
        need(p['schema']=='b05-prior-usage-1' and p['history_status']=='closed','UNCLOSED_HISTORY')
        self.context,self.head,self.parent=map(oid,(p['context'],p['head'],p['parent']))
        self.ordinal=num(p['ordinal'],0,63)
        self.history_heads={self.head}
        self.after=num(p['observed_us'])
        self.history=oid(p['owner_history_pin'])
        self.history_pins={self.history}
        self.source=oid(p['source_rule'])
        self.roles=oid(p['role_policy'])
        old=triples(p['prior_exposure'],98304)
        self.retained=opaque_set(p['retention'])
        need(self.retained and self.retained<=old.keys(),'RETENTION_NOT_PRIOR')
        self.ids=set(old)
        self.groups={g for g,c in old.values()} | opaque_set(p['prior_training_groups'])
        self.prompts=opaque_set(p['prior_prompts'])
        need(len(self.prompts)>=len(old),'INCOMPLETE_PRIOR_PROMPT_IDENTITIES')
        self.contents={c for g,c in old.values()}
        extras=vec(p['extra_controls'],16)
        need(all(type(x) is str and re.fullmatch('[a-z][a-z0-9_]{0,40}',x) for x in extras)
             and extras==sorted(set(extras)) and not set(BASE).intersection(extras),'CONTROL_REGISTRY')
        self.arms=BASE+tuple(extras)
        budget=p['budget']
        fields(budget,'meter currency per_arm total')
        oid(budget['meter'])
        need(type(budget['currency']) is str and re.fullmatch('[A-Z]{3}',budget['currency']),'CURRENCY')
        self.contract=oid(p['budget_contract'])
        need(hashlib.sha256(canonical(budget)).hexdigest()==self.contract,'BUDGET_PIN')
        self.cap=cost(budget['per_arm'])
        self.limit=cost(budget['total'])
        need(self.cap[0] and fits(self.cap,self.limit),'BUDGET_LIMITS')
        self.total=[0,0,0]
        self.receipts=set()
        self.used_plans=set()
        self.candidates={self.parent}
        self.notes=[]
        self.rows=[]
        self.stopped=False

    def use(self,value):
        need(oid(value) not in self.receipts,'REUSED_RECEIPT')
        self.receipts.add(value)

    def plan(self,p,pin):
        need(not self.stopped and len(self.rows)<3,'STOPPED')
        fields(p,'schema window preregistration prior_history_pin calibration_lock source_rule role_policy '
                 'rights_receipt grouping_receipt no_feedback_receipt alignment_receipt custody_receipt '
                 'budget_contract generator evaluator observer custodian frozen_us minimum_window_us '
                 'start_us end_us sealed_us selected artifacts roster calibration_roster tasks probe_prompts training_groups sealed_sha256')
        need(p['schema']=='b05-blind-window-1','SCHEMA')
        for name in ('sealed_sha256','calibration_lock','preregistration','custody_receipt','no_feedback_receipt'):
            self.use(p[name])
        for name in ('rights_receipt','grouping_receipt','alignment_receipt'):
            oid(p[name])
        need(p['prior_history_pin']==self.history and p['source_rule']==self.source and
             p['role_policy']==self.roles and p['budget_contract']==self.contract,'POLICY_OR_HISTORY')
        need(len({oid(p[k]) for k in ('generator','evaluator','observer','custodian')})==4,'DECLARED_ROLES')
        f,d,s,e,t=(num(p[k]) for k in ('frozen_us','minimum_window_us','start_us','end_us','sealed_us'))
        need(self.after<f<s<e<=t and e-s>=d,'WINDOW_CHRONOLOGY')
        w=p['window']
        ident=binding(self.ordinal+1,self.head,self.context,w,p['preregistration'])
        need(w['run_plan'] not in self.used_plans,'RUN_PLAN_REUSE')
        self.used_plans.add(w['run_plan'])
        a=p['artifacts']
        need(type(a) is dict and a.keys()==set(self.arms) and p['selected'] in CONTROLS,'CONTROL_SET')
        for artifact in a.values(): oid(artifact)
        need(a['current']==self.parent and a['candidate'] not in self.candidates,'PARENT')
        self.candidates.add(a['candidate'])
        # Exact task projection of model_window_history._tasks. The prompt field is a digest.
        probes=opaque_set(p['probe_prompts'])
        training=opaque_set(p['training_groups'])
        tasks={}; prompts=set(); groups={'calibration':set(),'evaluation':set()}
        for r in vec(p['tasks'],131072,1):
            fields(r,'id prompt group partition')
            i,g,h=map(oid,(r['id'],r['group'],r['prompt']))
            kind=r['partition']
            need(kind in groups and i not in tasks and h not in prompts,'TASK_ALIAS')
            tasks[i]=(kind,g,h); prompts.add(h); groups[kind].add(g)
        need(list(tasks)==sorted(tasks) and groups['calibration'],'TASK_ORDER_OR_CALIBRATION')
        independent(prompts,probes,'PROBE_ALIAS')
        live=groups['evaluation']
        need(20<=len(live)<=4096,'INSUFFICIENT_GROUPS')
        independent(live,self.groups|training|groups['calibration'],'GROUP_EXPOSURE')
        blind=triples(p['roster'],32768)
        trial={i for i,(kind,g,h) in tasks.items() if kind=='evaluation'}
        cal=triples(p['calibration_roster'],32768)
        need(set(cal)==tasks.keys()-trial and all(cal[i][0]==tasks[i][1] for i in cal),'CALIBRATION_ALIGNMENT')
        calcontents={v[1] for v in cal.values()}
        need(trial==blind.keys() and all(blind[i][0]==tasks[i][1] for i in trial),'ROSTER_ALIGNMENT')
        independent(trial,self.ids,'TASK_EXPOSURE')
        independent(self.prompts,{tasks[i][2] for i in trial},'PROMPT_EXPOSURE')
        norm={v[1] for v in blind.values()}
        independent(norm,self.contents|calcontents,'CONTENT_EXPOSURE')
        self.groups.update(live|groups['calibration']|training)
        self.prompts.update(prompts|probes)
        self.contents.update(norm|calcontents)
        self.ids.update(tasks)
        sizes=collections.Counter(g for g,c in blind.values())
        self.rows.append(dict(plan=oid(pin),window=ident,selected=p['selected'],fresh=len(trial),
            groups=len(live),max_per_group=max(sizes.values()),retained=len(self.retained),
            calibration=len(tasks)-len(trial),arms=len(a),assigned=(len(trial)+len(self.retained))*len(a),
            status='not_reconciled'))
        self.ordinal+=1
        return trial

    def reconcile(self,plan,receipt,trial):
        fields(receipt,'schema plan_sha256 sealed_sha256 usage_receipt next_history_pin next_head '
                       'disclosure_us terminal_us status arms generation')
        row=self.rows[-1]
        need(receipt['schema']=='b05-blind-usage-1' and receipt['plan_sha256']==row['plan']
             and receipt['sealed_sha256']==plan['sealed_sha256'],'RECEIPT_PLAN')
        self.use(receipt['usage_receipt'])
        need(plan['sealed_us']<num(receipt['disclosure_us'])<=num(receipt['terminal_us']),'DISCLOSURE')
        self.after=receipt['terminal_us']
        need(receipt['status'] in ('completed','aborted'),'TERMINAL')
        row['status']=receipt['status']
        need(type(receipt['arms']) is dict and receipt['arms'].keys()==set(self.arms),'MISSING_ARM')
        row['counts']={}
        for name in self.arms:
            arm=receipt['arms'][name]
            fields(arm,'artifact fixed_cost meter_receipt tasks')
            need(arm['artifact']==plan['artifacts'][name],'ARTIFACT_DRIFT')
            self.use(arm['meter_receipt'])
            tasks=arm['tasks']
            need(type(tasks) is dict and tasks.keys()==trial|self.retained,'UNASSIGNED_OR_OMITTED_TASK')
            spend=cost(arm['fixed_cost'])
            out={}
            for kind,ids in (('fresh',trial),('retention',self.retained)):
                counts=collections.Counter()
                for i in ids:
                    run=tasks[i]
                    fields(run,'state usage_receipt cost')
                    state=run['state']
                    need(state in STATES,'TERMINAL_STATUS')
                    self.use(run['usage_receipt'])
                    counts[state]+=1
                    spend=plus(spend,cost(run['cost']))
                out[kind]=statuses(counts,len(ids))
                if out[kind]['noncompletion']:
                    self.notes.append('NONCOMPLETION')
            out['spent']=spend
            row['counts'][name]=out
            self.total=plus(self.total,spend)
            if not fits(spend,self.cap):
                self.notes.append('ARM_OVER_BUDGET')
        if not fits(self.total,self.limit):
            self.notes.append('TOTAL_OVER_BUDGET')
        new_head=oid(receipt['next_head']); new_pin=oid(receipt['next_history_pin'])
        need(new_head not in self.history_heads and new_pin not in self.history_pins,'HISTORY_NOT_ADVANCED')
        self.history_heads.add(new_head); self.history_pins.add(new_pin)
        self.head,self.history=new_head,new_pin
        if receipt['status']=='aborted':
            need(receipt['generation'] is None,'ABORT_HAS_DECISION')
            self.notes.append('ABORTED')
        else:
            g=receipt['generation']
            self.use(g['consumer_receipt'])
            self.parent=generation(g,plan['window'],plan['artifacts'])
            row['reported_decision']=g['decision']
            if g['decision']=='no_update':
                self.notes.append('PARENT_RETAINED')
        self.stopped=bool(self.notes)

    def result(self):
        notes=set(self.notes)
        if len(self.rows)!=3:
            notes.add('THREE_GENERATIONS_INCOMPLETE')
        if any(r['status']=='not_reconciled' for r in self.rows):
            notes.add('UNRECONCILED_WINDOW')
        return dict(**OUT,reported_windows=self.rows,cost_units=['wall_us','energy_uj','currency_microunits'],
            declared_spent=self.total,metadata_complete=not notes,
            stops=sorted(notes | {'NO_SCORE_OR_AUTHORITY_VERIFICATION'}))

def inventory():
    d=load(HERE/'inventory.json',INDEX)
    need(d['verified_eligible_groups']==0 and d['decision']=='NO_UPDATE','INDEX')
    return dict(**OUT,metadata_complete=False,verified_eligible_groups=0,
        declared_spent=None,tracked_index_sizes=[d[k]['tracked'] for k in ('chain','private')],
        stops=['NO_ADMISSIBLE_REGISTRATION','NO_PINNED_BLIND_WINDOWS','NO_RESOURCE_RECEIPTS'])

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--require-complete',action='store_true')
    parser.add_argument('--prior',nargs=2,metavar=('FILE','PIN'))
    for name in ('--plan','--usage'):
        parser.add_argument(name,nargs=2,action='append',default=[],metavar=('FILE','PIN'))
    args=parser.parse_args()
    try:
        if not args.prior and not args.plan and not args.usage:
            report=inventory()
        else:
            need(args.prior and 1<=len(args.plan)<=3 and
                 len(args.plan)-1<=len(args.usage)<=len(args.plan),'CUSTODY_SEQUENCE')
            a=Audit(load(*args.prior))
            for n,(path,pin) in enumerate(args.plan):
                p=load(path,pin)
                trial=a.plan(p,pin)
                if n<len(args.usage):
                    a.reconcile(p,load(*args.usage[n]),trial)
            report=a.result()
    except (TypeError,ValueError,KeyError,RecursionError,OSError,OverflowError) as e:
        reason=str(e) if type(e) is ValueError and re.fullmatch('[A-Z_]+',str(e)) else 'MALFORMED_METADATA'
        print(json.dumps(dict(**OUT,metadata_complete=False,stops=[reason]),sort_keys=True))
        return 2
    print(json.dumps(report,sort_keys=True,indent=2))
    return 3 if args.require_complete and not report['metadata_complete'] else 0

if __name__=='__main__':
    raise SystemExit(main())
