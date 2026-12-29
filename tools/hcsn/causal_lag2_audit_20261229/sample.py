"""Independent roster, exact-duplicate and alias checks. Never returns any text spans."""
import hashlib
import re
import unicodedata
import yaml
import numpy as np
import json
from replay import books,FILES,SECOND,FIRST,order,need,sha


def normalized(s):
    clean=unicodedata.normalize('NFKD',s).casefold()
    return ''.join(c for c in clean if c.isalnum())


def nameforms(s):
    # Preserve full names and versions omitting expansions in parentheses.
    result=set()
    for line in (s,re.sub(r'\([^)]*\)','',s)):
        fields=line.split(',',1)
        for v in (line,' '.join(reversed(fields))):
            key=normalized(v)
            if key:result.add(key)
    return result


def aliases(folders):
    seen=set()
    author_ids=set()
    totals=[]
    names=0
    forbidden=nameforms('Lewis Carroll')|nameforms('Charles Lutwidge Dodgson')
    for group in FILES:
        current=[]
        for b in books(group):
            raw=(folders[group]/'metadata'/f"{b['id']}.yaml").read_bytes()
            need(hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==b['metadata_blob_sha1'],
                 'metadata object')
            doc=yaml.load(raw,Loader=yaml.BaseLoader)
            need(int(doc['identifiers']['gutenberg'])==b['gutenberg_id'],'catalog ID')
            person=doc['creator']['author']
            identifier=int(person['gutenberg_agent_id'])
            need(identifier not in author_ids,'agent collision')
            author_ids.add(identifier)
            current.append(identifier)
            alternatives=person.get('alias',person.get('aliases',[]))
            if isinstance(alternatives,str):alternatives=[alternatives]
            names+=len(alternatives)
            forms=set().union(*(nameforms(s) for s in [person['agent_name'],b['author'],*alternatives]))
            need(forms and not forms.intersection(forbidden|seen),'name collision')
            seen.update(forms)
        totals.append(current)
    return dict(unique_agent_ids=len(author_ids),metadata_aliases=names,distinct_normalized=len(seen),
                groups=list(FILES),agent_ids=totals,collision_count=0)


def overlap(current,previous):
    result={}
    def count(key):
        now=[key(x) for x in current]
        earlier=set(key(y) for y in previous)
        return dict(repeated_after_first=len(now)-len(set(now)),present_in_previous=sum(r in earlier for r in now))
    for name,fun in [('window',lambda b:b),('prefix',lambda b:b[:64]),('common',lambda b:b[64:])]:
        result[name]=count(fun)
    lag=lambda row:[row[65+i:129+i] for i in (0,32,128,256)]
    now=[v for row in current for v in lag(row)]
    prior=set(v for row in previous for v in lag(row))
    prefixes={row[:64] for row in previous+current}
    result['all_64_target_segments']=dict(count=len(now),repeated_after_first=len(now)-len(set(now)),
              present_in_previous=sum(v in prior for v in now),equal_to_any_prefix=sum(v in prefixes for v in now))
    return result


def sample(folder,third,report,previous):
    docs=books('newbooks' if third else 'reserve')
    starts=json.loads((SECOND/'positions.json').read_bytes())
    old=json.loads((FIRST/'windows.json').read_bytes())['windows']
    raw_windows=[]
    later=[]
    prior_intervals=0
    for b,record in zip(docs,report['records'],strict=True):
        data=(folder/b['file']).read_bytes()
        need(len(data)==b['bytes'] and sha(data)==b['sha256'],'body identity')
        ranking=order(b,third)
        span=ranking[:128 if third else 176]
        need(min(np.diff(sorted(span)))>=385 and min(span)>=b['body_start']+1024 and
             max(span)+385<=b['body_end']-1024,'intervals')
        if not third:
            dev=old[b['id']]
            need(span[:128]==dev['positions'] and starts[b['id']]==span[128:],'rank identity')
            for s in dev['excluded']:
                need(all(max(s,k)>=min(s+4610,k+385) for k in span),'old ranges')
                prior_intervals+=1
            previous.extend([data[k:k+385] for k in span[:128]])
        chosen=span if third else span[128:]
        need(b['id']==record['id'] and chosen==record['positions'],'recorded offsets')
        blocks=[data[k:k+385] for k in chosen]
        same=sum(x[:64]==blocks[(i-1)%len(blocks)][:64] for i,x in enumerate(blocks))
        need(same==record['same_prefixes']==0 and len(set(blocks))==record['unique'],'alignment')
        raw_windows.extend(blocks)
        later.append([chosen[i-1]>k for i,k in enumerate(chosen)])
    detail=dict(windows=len(raw_windows),previous_windows=len(previous),old_excluded=prior_intervals,
                repeated_paired_prefixes=0,interval_collisions=0,exact_match=overlap(raw_windows,previous),
                wrong_source_later=int(np.sum(later)),wrong_source_earlier=int(np.size(later)-np.sum(later)))
    previous.extend(raw_windows)
    return detail,np.asarray(later)
