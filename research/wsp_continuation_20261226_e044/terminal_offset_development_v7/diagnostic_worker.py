"""Bounded worker for one fixed eight-world replay block."""
from collections import Counter
from pathlib import Path
import argparse,gzip,io,json,os,resource,sys,time,zipfile
from diagnostic_common import authorize,checked,runtime_check,canonical,pin,Rejection

def put(path,raw):
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())

def run(args):
    start=time.monotonic();cpu=time.process_time();p,protocol=authorize(args.protocol,args.authority)
    runtime=runtime_check(p);inputs={k:checked(v) for k,v in p['inputs'].items()}
    sys.path.insert(0,p['inherited_source_root'])
    import context,worlds,baseline_certificate as cert
    import risk_graph as risk
    import terminal_offset_program as program
    from diagnostic_world import replay_one
    block=next(x for x in p['worker_blocks'] if x['id']==args.block);out=Path(args.output)
    model=json.loads(gzip.decompress(inputs['MODEL.private.json.gz']))
    ctx,actor,own,enumerate_states=context.load_model_context(model)
    for a in actor.network.values():a.flags.writeable=False
    publics=json.loads(inputs['TRAIN_PUBLICS.json' if block['cohort']=='train' else 'SELECTION_PUBLICS.json'])
    if block['cohort']=='train':
        rows=json.loads(gzip.decompress(inputs['TRAIN_PMFS_00.private.json.gz']))+json.loads(gzip.decompress(inputs['TRAIN_PMFS_01.private.json.gz']))
    else:rows=json.loads(gzip.decompress(inputs['SELECTION_PMFS.private.json.gz']))
    counts=Counter();reports=[];physical=[];progress={}
    try:
        for wi in range(block['start'],block['stop']):
            r,w=replay_one(p,block,wi,publics[wi],rows[wi],ctx,actor,own,enumerate_states,model,worlds,risk,cert,program,counts,progress)
            reports.append(r);physical.append(w);progress.clear()
    except Exception as exc:
        failure=exc.evidence if isinstance(exc,Rejection) else {'reason':type(exc).__name__,'message':str(exc)}
        record={'schema':'hepta-terminal-development-worker-failure','block':block,'completed':False,
            'failure':failure,'counts':dict(counts),'completed_worlds':reports,'physical_words':physical,
            'partial_current_world':progress,'protocol':pin(protocol),'runtime':runtime,
            'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
            'peak_RSS_KiB_at_receipt':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'retention_scope':'ordinary exceptions attempt a full receipt; hard CPU/FSIZE/AS failures may retain only partial bytes'}
        put(out/'FAILURE.private.json.gz',gzip.compress(canonical(record),mtime=0))
        raise
    if pin(checked(p['inputs']['MODEL.private.json.gz']))!=pin(inputs['MODEL.private.json.gz']):raise AssertionError('checkpoint changed')
    record={'schema':'hepta-terminal-development-worker-result','block':block,'completed':True,
        'counts':dict(counts),'protocol':pin(protocol),'runtime':runtime,
        'new_public_draws':0,'new_fits':0,'checkpoint_edits':0,
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start}
    members={'WORLDS.private.json.gz':gzip.compress(canonical(reports),mtime=0),
             'PHYSICAL_WORDS.private.json.gz':gzip.compress(canonical(physical),mtime=0)}
    record['peak_RSS_KiB_at_receipt']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    record['RSS_scope']='own Linux peak through compressed-member construction; parent records cumulative child peak after exit'
    record['members']={k:pin(v) for k,v in members.items()};members['RESULT.json']=canonical(record)
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_STORED) as z:
        for name,value in members.items():z.writestr(name,value)
    payload=memory.getvalue()
    if len(payload)>p['caps']['worker_zip_bytes']:
        put(out/'OVERSIZE_FAILURE.private.zip',payload)
        raise ValueError('nominal output cap exceeded; failure bytes retained subject to hard FSIZE, possibly partial; no complete result')
    put(out/'OUTPUTS.private.zip',payload)
    print(json.dumps({'completed':True,'block':block['id'],'outputs':pin(payload),'counts':dict(counts)}),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('protocol','authority','block','output'):parser.add_argument('--'+name,required=True)
    run(parser.parse_args())
