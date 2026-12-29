"""Rebuild the two genuine provider replies independently of the Rust run."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'int01_reconcile_20261229')]
from same_job import original,need,sha,online,job
from large_probe import expected,report
import aliases


def example(repo):
    manifest=aliases.records(repo)
    saved=json.loads((repo/'research/hcsn_int01_reconcile_20261229/ALIASES.json').read_bytes())
    need(manifest==saved,'prior examples')
    choices=[r for r in manifest['matches'] if (r['size'],r['generation'],r['index'])==('1B',2,3)]
    need(len(choices)==1 and choices[0]['lane']==5 and choices[0]['offset']==215,'unique example')
    return choices[0]


def streams(repo):
    record=example(repo)
    base=expected(repo,'ONE')
    prior=base[2,2][1][-192:]
    src,stream=base[2,3]
    altered=bytearray(src)
    altered[215]^=1
    reply=stream[-192:]
    need(all(src[k*40:k*40+16]==prior[k*24:k*24+16] for k in range(8)),'prior output')
    need(src!=altered and altered.hex()==record['source'] and reply.hex()==record['reply'] and
         sha(src)==record['original'],'one prior bit')
    events=[dict(completed=8,end='ok',staged_bytes=192,lane_writes=[])]
    prefix=bytes.fromhex(sha(job.canonical(events)))+struct.pack('>BBBBH',2,2,3,0,192)
    need(stream==prefix+src+reply,'original execution')
    return {'original':(src,stream),'alternate':(bytes(altered),prefix+altered+reply)}


def summarize(cases):
    expected={}
    for key,(src,stream) in cases.items():
        need(len(src)==320 and len(stream)==550 and stream[35:38]==b'\0\0\xc0'
             and stream[38:358]==src,'wire status')
        reply=stream[-192:]
        expected[key]=dict(wire=report(src,stream),file=sha(b'\0'+src+reply),answer=sha(reply),status=0)
    a,b=expected['original'],expected['alternate']
    need(a['file']!=b['file'] and a['wire']['events']==b['wire']['events'] and a['answer']==b['answer']
         and a['wire']['request']!=b['wire']['request'] and a['wire']['wire']!=b['wire']['wire'],
         'distinct sources and identical success')
    return expected


def run(repo,library,compiler):
    files=original.fixture(repo,compiler)
    files['trace.so']=library.read_bytes()
    need(sha(files['trace.so'])==online.core.LIBRARY,'image')
    cases=streams(repo)
    actual={}
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        work=Path(tmp)
        for k,v in files.items():
            path=work/k
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(v)
        for key,(src,response) in cases.items():
            process=subprocess.run([sys.executable,'-I','-B',str(work/'issue.py'),'2','2','3'],
                                   input=src,cwd=work,capture_output=True,timeout=75)
            need(not process.returncode and not process.stderr and process.stdout==response,'provider')
            actual[key]=src,process.stdout
    return summarize(actual)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','library','compiler'):
        cli.add_argument(name,type=Path)
    a=cli.parse_args()
    print(json.dumps(run(a.repo,a.library,a.compiler),sort_keys=True,indent=2))

