"""Produce a complete separate library test stage, retaining the isolated live test."""
from pathlib import Path
from v2_job import HERE,job,once,need,sha,package
import argparse


def extended(repo,old,later,assets,size,direct=False):
    tree,peer,plan,base=package(repo,old,later,assets,size,direct)
    src=base.decode()
    if size=='0.5B':
        controls=job.harness(repo)
        nested=controls[controls.index("PARENT='journal::"):controls.index('def monitor(')]
        src=src[:src.index('def outer_harness(')]+nested+(HERE/'suite.py').read_text()+'\n'+src[src.index('def monitor('):]
        src=once(src,"        args+=['--exact',exact]", """        args+=['--exact',exact]
    else:
        args+=['--skip','cell_journal::tests::temporal::mixed::physical::']""")
        src=once(src,"    home=root/'test-home'","    home=root/('test-home' if exact else 'suite-home')")
        src=once(src,'if len(names)//25!=count//25 or not count:', 'if not count:')
        oldline='    out,info=run_selected(binary,work,listing)'
        src=once(src,oldline,"""    qualified=separate_suite(binary,work,listing)
"""+oldline+"""
    info['separate_suite']=qualified""")
    # Compact transport only. No change to the binary, inference or log checks.
    src=once(src,"    print('RESULT',json.dumps(row", """    import zlib
    data=row['diagnostics']['observed']
    rows=json.dumps(data.pop('trace_frames'),sort_keys=True,separators=(',',':')).encode()
    data['trace_frames_sha256']=sha(rows)
    data['trace_frames_b64z']=base64.b64encode(zlib.compress(rows,9)).decode()
    print('RESULT',json.dumps(row""")
    compile(src,'v2-stage','exec')
    return tree,peer,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','old','later','assets','output'):
        p.add_argument(k,type=Path)
    p.add_argument('size',choices=['0.5B','1B'])
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,peer,plan,raw=extended(a.repo,a.old,a.later,a.assets,a.size,a.direct)
    with a.output.open('xb') as f:
        f.write(raw)
    print(len(raw),sha(raw),tree['index_sha256'],sha(peer),sha(plan))
