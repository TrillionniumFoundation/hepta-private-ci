"""Rebuild five versioned states independently and check original captures when present."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from .audit import independent_basis,independent_image
from .field import Stem,Table,Physical,EMPTY,NUM,D,OFFSET,SOURCES,symbols,require
from .protocol import Dictionary,operations
from .store import NONE,record,check


def check_archives(models,edits,report,captures=None,restore=None):
    model = Stem(models,edits)
    if restore:
        restore.mkdir(parents=True)
    result = {}
    oracle = Dictionary()
    owners = [(0,NONE,EMPTY,EMPTY)]*SOURCES
    directions = independent_basis()
    for gen,(_,source,k,op,v) in enumerate(operations(),1):
        _,rev,old,new = oracle.put(source,k,op,v)
        owners[source] = (rev,NONE,EMPTY,EMPTY) if op=='undo' else (rev,k,old,new)
        if gen not in (240,480,720,960,968):
            continue
        for tag,engine in [('physical',Physical(model,None)),('table',Table())]:
            if tag=='physical':
                body = independent_image(oracle,directions,model.origin)
            else:
                body = bytes(oracle.full())
            rows = [s for s in report[tag]['checkpoint_trace'] if s['generation']==gen]
            digest = sha256(body).hexdigest()
            require(len(rows)==1 and rows[0]['body']==digest,'body checkpoint')
            name = tag+('' if gen==968 else '-'+str(gen))+'.bin'
            payload = record(engine.kind,model.parent,gen,owners,body)
            captured = bool(captures and (captures/name).exists())
            if captured:
                require((captures/name).read_bytes()==payload,'capture mismatch')
            if restore:
                output = restore/name
                with output.open('xb') as f:
                    f.write(payload)
                require(output.read_bytes()==payload,'restored copy')
            count,meta,recovered = check(payload,engine,model.parent)
            require(count==gen and owners==meta,'metadata')
            require(np.array_equal(engine.read(recovered,np.arange(NUM)),oracle.full()),'content')
            item = dict(generation=gen,body_sha256=digest,payload_sha256=sha256(payload).hexdigest(),
                        bytes=len(payload),captured=captured,revisions=oracle.revisions.copy())
            if tag=='physical':
                _,values = model.decode(np.arange(D-40))
                require(np.array_equal(values[:OFFSET],model.lexicon) and
                        not np.any(values[OFFSET+NUM:]) and
                        np.array_equal(symbols(values[OFFSET:OFFSET+NUM]),oracle.full()),'physical')
                item['matrix_sha256'] = sha256(model.selected.tobytes()).hexdigest()
                item['changed_from_phrase_matrix'] = int(np.count_nonzero(model.origin!=model.selected))
                item['field_nonzero'] = int(np.count_nonzero(np.frombuffer(body,dtype='<i8',count=4*D)))
            result[name] = item
    if captures:
        require({p.name for p in captures.glob('*.bin')}=={k for k,v in result.items() if v['captured']},
                'unexpected files')
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for item in ('models','edits','report'):
        p.add_argument(item,type=Path)
    p.add_argument('--captures',type=Path)
    p.add_argument('--restore',type=Path)
    args = p.parse_args()
    print(json.dumps(check_archives(args.models,args.edits,json.loads(args.report.read_bytes()),
                                     args.captures,args.restore),sort_keys=True,indent=2))
