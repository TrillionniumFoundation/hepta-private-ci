"""Rebuild the two transmitted Python sources and independently recompute every reply field."""
import ast
import base64
import json
import zlib
from prepare import REPORT,profile,package,confirm,parse
from witness import raw,tag,sha256,need,code


def messages(folder=REPORT):
    return [[parse(folder/f'REQUEST{i}.json'),parse(folder/name)] for i,name in [(1,'FIRST.json'),(2,'SECOND.json')]]


def source(p,ask):
    # The compact records use sorted keys. Restore the original insertion order for Python repr.
    fields='step scope ticket '+('challenge' if ask['step']==1 else 'other challenge session tip')
    need(set(fields.split())==set(ask),'message fields')
    script=package(p,{k:ask[k] for k in fields.split()})
    encoded,=[q.value for q in ast.walk(ast.parse(script)) if isinstance(q,ast.Constant) and isinstance(q.value,str)]
    return zlib.decompress(base64.b64decode(encoded,validate=True))


def transcript():
    jobs=parse(REPORT/'JOBS.json')
    p=profile()
    (a,first),(b,second)=messages()
    need(a['step']==1 and b['step']==2 and a['ticket']==b['ticket']
         and a['challenge']!=b['challenge'] and b['session']==first['answer']['session'],'task')
    target=confirm(p,a,first)
    need(target==confirm(p,b,second),'durable sequence')
    programs=[]
    for index,q in enumerate([a,b],1):
        data=source(p,q)
        claimed=jobs[f'remote_{index}']
        need(sha256(data).hexdigest()==claimed['program_sha256'] and code(claimed['job_id_sha256']),'job metadata')
        programs.append(dict(bytes=len(data),sha256=sha256(data).hexdigest()))
    need(jobs['remote_1']['job_id_sha256']!=jobs['remote_2']['job_id_sha256'],'distinct jobs')
    return dict(scope=tag(p),stream=p['stream'],bound_tip=target,programs=programs,
                same_ticket=True,unique_challenges=2,record_bytes=first['bytes'],version=[8,9],
                statuses=[first['answer']['status'],second['answer']['status'],second['alternate']['status']],
                removed_by_second_job=second['temporary_directory_removed'],
                signed_attestation=False,boot_cycle=False,active_service=False)


if __name__=='__main__':
    print(json.dumps(transcript(),indent=2))
