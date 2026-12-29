"""Adversarial local transport fixtures, never a publication request."""
import argparse
import copy
import json
from pathlib import Path
import numpy as np

if __package__:
    from . import graph as g
else:
    import graph as g


def mutations(folder,profile,size):
    cases = {}
    stem = g.parse((folder/'stem.json').read_bytes())
    event = g.parse((folder/'event.json').read_bytes())
    root = profile['stem_sha256']
    g.verify_descriptor(stem,size,'stem',None)
    g.verify_descriptor(event,size,'event',root)

    def denied(name,fn,*args):
        try:
            fn(*args)
        except ValueError as exc:
            cases[name] = str(exc)
        else:
            raise AssertionError(name+' unexpectedly accepted')

    for item in ['shape','role','offset','element_offset','encoding','zero','oversize',
                 'omit','order','rule','name','mode','output','decoder','relabel_variable_count',
                 'duplicate_numeric_position']:
        changed = copy.deepcopy(stem)
        spec = changed['spec']
        groups = spec['numerical_parts']
        layout = groups[1]['layout']
        terms = layout['variables']
        if item=='shape':
            terms[0]['shape'].reverse()
        elif item=='role':
            layout['index'] = 2
        elif item=='offset':
            terms[1]['byte_offset'] = 0
        elif item=='element_offset':
            terms[1]['element_offset'] += 1
        elif item=='encoding':
            layout['encoding'] = 'F32BE'
        elif item=='zero':
            layout['bytes'] = 0
        elif item=='oversize':
            layout['bytes'] = g.LIMIT+4
        elif item=='omit':
            groups.pop()
            changed['content'].pop()
        elif item=='order':
            terms[2],terms[4] = terms[4],terms[2]
        elif item=='rule':
            spec['operator'] = 'all-drives'
        elif item=='name':
            terms[2]['name'] = terms[4]['name']
        elif item=='mode':
            spec['kind'] = 'event'
        elif item=='output':
            spec['output_layout_sha256'] = spec['layout_sha256']
        elif item=='decoder':
            spec['decoder_sha256'] = 'f'*64
        elif item=='relabel_variable_count':
            spec['stored_scalars'] = spec['expanded_scalars']
        elif item=='duplicate_numeric_position':
            changed['content'][1]['index'] = 0
        # Allow the fixture itself to replace its internal digests.
        for part,row in zip(groups,changed['content'],strict=True):
            h = g.digest(g.canonical(part['layout']))
            row['layout_sha256'] = part['layout_sha256'] = h
        spec['layout_sha256'] = g.digest(g.canonical(groups))
        changed['spec_sha256'] = g.digest(g.canonical(spec))
        denied(item,g.verify_descriptor,changed,size,'stem',None)

    denied('borrow_parent',g.verify_descriptor,event,size,'event','1'*64)
    denied('trailing_json',g.parse,g.canonical(stem)+b' ')
    denied('duplicate_key',g.parse,b'{"n":2,"n":2}\n')
    denied('unrelated_header',g.load_parts,folder,size,'stem',profile['event_sha256'])
    for index,part in enumerate(stem['spec']['numerical_parts']):
        layout = part['layout']
        raw = (folder/layout['file']).read_bytes()
        expected = stem['content'][index]['payload_sha256']
        g.payload(raw,layout,expected)
        for kind,blob in [('truncate',raw[:-1]),('extend',raw+b'0'),
                          ('flip',raw[:-1]+bytes([raw[-1]^1]))]:
            denied(kind+'_'+str(index),g.payload,blob,layout,expected)
        invalid = np.array([np.nan],dtype=g.TYPES[layout['encoding']]).tobytes()
        blob = invalid+raw[len(invalid):]
        denied('nonfinite_'+str(index),g.payload,blob,layout,g.digest(blob))
    desc,arrays = g.load_parts(folder,size,'event',profile['event_sha256'],root)
    g.event_output(desc,arrays)
    swapped = dict(arrays)
    swapped['MEM.scale'],swapped['LEARN.scale'] = arrays['LEARN.scale'],arrays['MEM.scale']
    denied('swapped_event',g.event_output,desc,swapped)
    return cases


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('archive',type=Path)
    p.add_argument('index',type=Path)
    a = p.parse_args()
    idx = g.parse(a.index.read_bytes())
    results = {s:mutations(a.archive/s,idx['profiles'][s],s) for s in g.SIZES}
    print(json.dumps(results,indent=2,sort_keys=True))
