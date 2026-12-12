"""Local proposal adapter and exact direct editing on the V7 archived Q24 panel."""
from pathlib import Path
import argparse
import importlib.util
import json
import lzma
import hashlib
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from local_owner import Epoch, Store, Inadmissible, digest, need, canonical
from ridge import fit, infer, forward

PINS={
 'action_edit/cell_head_identity.py':'f884d851bb01a467684c9f3661fe15f13fcbf028d29eee9b077a5e5eb564d5d9',
 'action_edit/study_artifacts.tar.xz':'6fb4fb8cdd7172a3480e3625e15cdb9b35c358bee8092061a3e8a54a57126edb',
 'semantic_circuit/slots.py':'53295b1c5c9d7b64e35b02f43106a77f603bb5d34372cea674369acdd6dd3591',
 'semantic_circuit/evaluate.py':'63b962a0f98400be8834dc64e25078eaf148319b613ca7ea48ee84cca6b5bd7c',
 'observed_action_stream/observe_id_join.py':'c89d07c09ad291c2aee18080b3cac9ddc436877ef273911f1cab8e9eb30f624b',
 'matched_head/MATCHED_RESULT.json.xz':'438bb59345b8f1d71242a2e2966adb822b0f156cfb606da236f9cd6221290c13'
}


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def read(root,name):
    x=(root/name).read_bytes()
    need(hashlib.sha256(x).hexdigest()==PINS[name],'pin '+name)
    return x


def load(root):
    need(__debug__,'archived input guard needs Python assertions')
    for name in PINS: read(root,name)
    direct=module('cell_head_identity',root/'action_edit/cell_head_identity.py')
    archive=module('native_join',root/'observed_action_stream/observe_id_join.py')
    raw=root/'observed_action_stream'
    with tarfile.open(root/'action_edit/study_artifacts.tar.xz','r:xz') as tar:
        dataset=tar.extractfile('frozen_inputs/dataset.json').read()
    with TemporaryDirectory() as d:
        p=Path(d)/'anonymous.json'
        p.write_bytes(dataset)
        train,test=archive.source(p)
    parts=json.loads(dataset)['splits']
    features={r['episode']['episode_id']:r['features_q24']
              for r in parts['router_fit']+parts['router_select']}
    profile=json.loads(lzma.decompress((raw/'edited.profile.json.xz').read_bytes()))
    epoch=Epoch('local-shadow-4379', 'native-archived-controller',
                profile['encoder_digest'],profile['generation'],3072,tuple('ABCD'),
                digest(['ordered-patch-class',PINS['semantic_circuit/slots.py']]),'archived_head')
    for branch in profile['branches']:
        direct.verify_cell_head_identity(branch['head'],epoch.encoder,epoch.generation)
    direct.verify_cell_head_identity(profile['router'],epoch.encoder,epoch.generation)
    # Independent signed-truncation arithmetic against all actual archived native logits.
    post={r['decision_digest']:r for r in map(json.loads,(raw/'resume.jsonl').read_bytes().splitlines())}
    pre={r['decision_digest']:r for r in map(json.loads,(raw/'prepare.jsonl').read_bytes().splitlines())}
    need(len(post)==len(pre)==16 and set(post)==set(pre),'archived roots')
    for rid,obs,claim,child,choice in train+test:
        a,b=pre[claim],post[claim]
        branch,=[r for r in profile['branches'] if r['edge_id']==b['selected_edge']]
        need(forward(profile['router'],features[rid])[0]==a['router_logits_q24'],'router forward')
        need(forward(branch['head'],features[rid])==(b['child_logits_q24'],False),'child forward')
        need(b['child_head_digest']==branch['head']['expected_head_digest'],'child identity')
        need(b['child_action_digest']==child,'action digest')
    ref=json.loads(lzma.decompress(read(root,'matched_head/MATCHED_RESULT.json.xz')))
    prior={row['width']:[epoch.roster[i] for i in row['methods']['dual']['choices']]
           for row in ref['conditions'] if row['target']=='proposal' and row['lambda']==2}
    return epoch,direct,archive,features,train,test,prior


def replay(store,entry,x,arc):
    rid,obs,decision,output,action=entry
    scope='historical-study'
    grant='synthetic-scope-'+rid
    pid='archived-observation-'+rid
    call='simulated-controller-entry-'+rid
    did='simulated-dispatch-'+rid
    options={a:digest(obs['actions'][a]) for a in store.epoch.roster}
    with store.tx() as u:
        u.allow(grant,scope,digest(['qualification-only',rid]))
        pre=u.begin(rid,grant,scope,'sim-turn-'+rid,digest(obs),digest(arc.visible(obs)),
                    list(options.items()),x)
        u.attempt(rid,pid,pre,store.epoch.model,digest(['archive',pre]))
        output_row=u.item(pid,0,output,proposal=(call,action,options[action],decision))
        u.dispatch(did,pid,0,call,action,options[action],digest(['sim-admit',call]),
                   digest(['sim-authorized',call]))
        u.finish(pid,'complete',digest([output_row]))
        u.terminal(rid,[pid],pid)
    bc=store.current()
    need(not bc.rows[-1].verified,'no premature success')
    public=arc.run_public(obs,action)
    result=digest(public)
    with store.tx() as u:
        u.outcome(did,[pid,0,call],'executed',result)
        u.evaluate(did,rid,options[action],result,all(public),digest(['public',rid,result]))
        u.seal(rid,[did])
    current=store.current()
    need(current.rows[-1].verified==all(public),'public outcome')
    need(current.rows[-1].features==bc.rows[-1].features and
         current.rows[-1].input_digest==bc.rows[-1].input_digest,'post-state contamination')
    return current


def cold(request):
    data=json.loads(sys.stdin.read())
    epoch=data['epoch']
    epoch['roster']=tuple(epoch['roster'])
    epoch=Epoch(**epoch)
    read(request,'action_edit/cell_head_identity.py')
    identity=module('cell_head_identity',request/'action_edit/cell_head_identity.py')
    store=Store(data['store'],epoch)
    packets=data['packets']
    def evaluate(cut):
        return {k:[infer(cut,epoch,identity,packet,x) for x in data['features']]
                for k,packet in packets.items()}
    print(canonical(store.apply_current(store.current(),evaluate)))


def experiment(root):
    epoch,identity,arc,features,train,test,prior=load(root)
    prefixes=[]
    with TemporaryDirectory() as temp:
        path=str(Path(temp)/'owner.db')
        store=Store(path,epoch)
        for i,entry in enumerate(train):
            cut=replay(store,entry,features[entry[0]],arc)
            need(len(cut.rows)==i+1,'prequential size')
            candidate=store.apply_current(cut,lambda x:fit(x,epoch,identity))
            prefixes.append(dict(n=i+1,frontier=cut.frontier,observed=candidate['head']['expected_head_digest'],
                                 verified=sum(r.verified for r in cut.rows)))
        active=store.current()
        packets={kind+str(w):fit(active,epoch,identity,verified=(kind=='public'),width=w)
                 for w in (31,epoch.width) for kind in ('proposal','public')}
        xs=[features[t[0]] for t in test]
        # Inference subprocess has no adapter channel to the teacher or public judge.
        req=dict(store=path,epoch=vars(epoch),features=xs,packets=packets)
        result=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),str(root),'--cold'],
                              capture_output=True,text=True,check=True,input=canonical(req))
        choices=json.loads(result.stdout)
        for width in prior:
            need(choices['proposal'+str(width)]==prior[width],'Q24 discrepancy vs prior FP64')
        for mode in ('proposal','public'):
            circuit=arc.Circuit('shared')
            for sample,entry in zip(active.rows,train,strict=True):
                if mode=='public' and not sample.verified:continue
                c,a=arc.visible(entry[1])
                circuit.update(c,a[epoch.roster[sample.action_index]])
            choices['semantic_'+mode]=[circuit.choose(*arc.visible(t[1])) for t in test]
        choices['native']=[r[-1] for r in test]
        sealed=digest(choices)
        stats={}
        for name,pred in choices.items():
            public=[(None if a is None else all(arc.run_public(r[1],a))) for a,r in zip(pred,test,strict=True)]
            stats[name]=dict(choices=pred,attempts=sum(p is not None for p in public),
                             public_pass=sum(p is True for p in public),
                             agree_native=sum(a==n for a,n in zip(pred,choices['native'])))
        need(sealed==digest(choices),'selection changed')
        norms={k:dict(head_sha256=v['head']['expected_head_digest'],n=v['n']) for k,v in packets.items()}
        # Full grant withdrawal invalidates all prior readout packets, even if the
        # selected public-only subpanel would coincidentally have been unchanged.
        with store.tx() as u:u.revoke('synthetic-scope-'+train[0][0])
        recovered=Store(path,epoch)
        after=recovered.current()
        need(len(after.rows)==7,'withdrawal')
        failed=0
        for v in packets.values():
            try:infer(after,epoch,identity,v,xs[0])
            except Inadmissible:failed+=1
        need(failed==4,'stale packet')
        rebuilt=fit(after,epoch,identity)
        fresh=Store(str(Path(temp)/'fresh.db'),epoch)
        for row in train[1:]:replay(fresh,row,features[row[0]],arc)
        need(rebuilt['head']==fit(fresh.current(),epoch,identity)['head'],'fresh subset mismatch')
        return dict(schema='observer-qualification-q24-v1',prefixes=prefixes,heads=norms,
                    choices_digest=sealed,selection=stats,stale_rejections=failed,
                    rebuilt_equal_to_fresh=True,public_fit_probes=8,public_fresh_recheck=7,
                    archived_native_inputs=16,archived_actions=16,archived_logits_reconstructed=96,
                    new_native_forwards=0,real_user_trajectories=0,
                    external_teachers_invoked=0,hidden_outcomes=0,native_ledger_updates=0)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('qualification',type=Path)
    p.add_argument('--cold',action='store_true')
    args=p.parse_args()
    if args.cold:cold(args.qualification.resolve())
    else:print(json.dumps(experiment(args.qualification.resolve()),sort_keys=True,indent=2))
