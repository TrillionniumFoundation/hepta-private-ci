"""Read and verify every tracked main-tree object in the isolated checkout.

Only counts and mismatched paths are emitted. This is complete content
identity coverage, distinct from focused semantic review of scientific code.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('checkout',type=Path,help='Clean checkout of pinned main494689d')
    parser.add_argument('--output',type=Path,default=Path(__file__).parent/'ENTIRE_MAIN_CONTENT_VERIFICATION.json')
    args=parser.parse_args()
    root=args.checkout.resolve()
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if commit!='494689d10dde0883f9140b9ed6c42f1c97833fac':
        raise ValueError('This audit protocol is pinned to main494689d')
    began=time.perf_counter()
    records=subprocess.check_output(['git','ls-files','--stage','-z'],cwd=root).split(b'\0')
    suffixes=collections.Counter();top=collections.Counter();lines=collections.Counter()
    mismatches=[];count=total=0;identity=[]
    for record in records:
        if not record:continue
        metadata,rawpath=record.split(b'\t',1)
        mode,expected,stage=metadata.decode().split()
        name=os.fsdecode(rawpath);path=root/name
        assert stage=='0'
        if mode=='120000':
            data=os.fsencode(os.readlink(path))
        elif mode in ('100644','100755'):
            data=path.read_bytes()
        else:
            raise ValueError(f'Unexpected tracked mode {mode}: {name}')
        digest=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        if digest!=expected:mismatches.append(name)
        identity.append([name,mode,digest,len(data)])
        count+=1;total+=len(data);suffix=path.suffix or '(none)'
        suffixes[suffix]+=1;top[name.split('/')[0]]+=1
        if suffix in ('.rs','.py','.md','.ts','.toml'):
            lines[suffix]+=data.count(b'\n')+int(bool(data) and not data.endswith(b'\n'))
    assert count==11575 and total==122456598 and not mismatches
    result=dict(base_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
                tracked_objects_read=count,all_blob_identities_match=not mismatches,
                total_bytes_read=total,mismatches=mismatches,
                extension_counts=dict(suffixes.most_common()),top_level_counts=dict(top.most_common()),
                source_line_counts=dict(lines),identity_summary_sha256=hashlib.sha256(json.dumps(identity,separators=(',',':')).encode()).hexdigest(),
                elapsed_seconds=time.perf_counter()-began,
                scope='Every tracked main file physically read and matched to its Git blob SHA, including symlink targets. This proves snapshot identity/completeness, not line-by-line semantic correctness, tests or security of all modules.')
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='extension_counts'},indent=2))


if __name__=='__main__':
    main()
