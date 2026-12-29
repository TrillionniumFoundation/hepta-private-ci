"""Run a caller-specified, already compiled G17A local binary on the fixed public inputs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from prepare import H, PACK, REFERENCE, load, need


def expected(row, mode, features):
    details={k:str(row[k]) for k in ('layout','observations','ties','largest_observed','manifest',
                                      'body','offset','choices','ordered','relative')}
    full=mode=='RESTORE'
    details.update(mode=mode,features=features,matrix=row['matrix'] if full else 'none',
                   scores=row['scores'] if full else 'none',original_verified='true' if full else 'false',
                   production='false')
    return details


def parse(line):
    need(line.endswith(b'\n') and line.count(b'\n')==1,'one stdout record')
    words=line.decode('ascii').strip().split(' ')
    need(words[0]=='G17A' and len(words)==17 and all(t.count('=')==1 for t in words[1:]),'fields')
    result=dict(w.split('=') for w in words[1:])
    need(len(result)==len(words)-1,'unique fields')
    return result


def run(binary,folder,dest):
    parts,rows=load()
    program=binary.resolve(strict=True)
    initial=H(program.read_bytes())
    need(all((folder/n).read_bytes()==b for n,b in parts.items()),'fixture files')
    dest.mkdir(mode=0o700)
    original_inputs=H(parts['features.i8'])
    checks=[]
    for mode in ('TOP1','RESTORE'):
        for i,row in enumerate(rows):
            # Read only the fragments needed by this call. The raw originals remain outside the CLI.
            stem=f'{i}-{mode}'
            output=dest/f'{i}.restored'
            args=[mode,row['manifest'],row['matrix'],str(folder/f'{i}.manifest'),
                  str(folder/f'{i}.body'),str(folder/'features.i8')]
            if mode=='RESTORE':
                args+=[str(folder/f'{i}.offset'),str(output)]
            c=subprocess.run([str(program),*args],capture_output=True,timeout=90)
            entry=dict(index=i,mode=mode,rc=c.returncode,stdout=c.stdout.decode('ascii'),
                       stderr_bytes=len(c.stderr),stderr_sha256=H(c.stderr))
            with (dest/'attempts.jsonl').open('a') as fp:
                fp.write(json.dumps(entry,sort_keys=True)+'\n')
            need(c.returncode==0 and c.stderr==b'','native exit '+stem)
            observed=parse(c.stdout)
            need(observed==expected(row,mode,original_inputs),'reference result '+stem)
            if mode=='RESTORE':
                need(output.read_bytes()==parts[f'{i}.i16le'],'original bytes '+stem)
            else:
                need(not output.exists(),'TOP1 output boundary')
            checks.append(entry)
            print('checked',stem,H(c.stdout),flush=True)
    need(initial==H(program.read_bytes()) and
         all((folder/n).read_bytes()==b for n,b in parts.items()),'unchanged inputs')
    original={f'{i}.restored':H((dest/f'{i}.restored').read_bytes()) for i in range(3)}
    report=dict(schema='G17A-rust-local-v1',program=initial,inputs=PACK,reference=REFERENCE,
                process_count=len(checks),observations=271,versions=3,version_rows=813,
                calls=checks,restored=original,training=False,new_samples=0,production=False)
    data=json.dumps(report,sort_keys=True,separators=(',',':')).encode()+b'\n'
    with (dest/'receipt.json').open('xb') as fp:
        fp.write(data)
    print('receipt',len(data),H(data))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('binary',type=Path)
    ap.add_argument('inputs',type=Path)
    ap.add_argument('dest',type=Path)
    args=ap.parse_args()
    run(args.binary,args.inputs,args.dest)
