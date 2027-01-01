"""Closed, pinned, own-law-only reader for the development177 risk gate."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import os
import re
import stat
import zlib
from exact_math import need

FILE_CAP=4<<20
EXPANDED_CAP=16<<20


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def unique(raw):
    need(type(raw) is bytes and len(raw)<=EXPANDED_CAP,'bounded JSON input')
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'duplicate JSON key');result[key]=value
        return result
    def integer(text):
        need(len(text.lstrip('-'))<=4933,'bounded JSON integer')
        return int(text)
    def floating(text):
        value=float(text);need(math.isfinite(value),'finite JSON float');return value
    return json.loads(raw,object_pairs_hook=pairs,parse_int=integer,parse_float=floating,
        parse_constant=lambda _:need(False,'nonfinite JSON constant'))


def read(ref,allowed,log):
    need(type(ref) is dict and type(ref['bytes']) is int and
         0<=ref['bytes']<=FILE_CAP and re.fullmatch('[0-9a-f]{64}',ref['sha256']),
         'bounded complete input pin')
    path=Path(ref['path']);need(path.is_absolute() and '..' not in path.parts and
         str(path) in allowed,'fixed explicit input path')
    for p in (path,*path.parents):
        need(not p.is_symlink(),'no input path symlink')
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(descriptor)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
             before.st_size==ref['bytes'],'regular exact input extent')
        chunks=[];left=before.st_size
        while left:
            chunk=os.read(descriptor,min(left,65536))
            need(bool(chunk),'complete descriptor read');chunks.append(chunk);left-=len(chunk)
        after=os.fstat(descriptor)
        fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
        need(tuple(getattr(before,x) for x in fields)==tuple(getattr(after,x) for x in fields),
             'stable input descriptor')
    finally:
        os.close(descriptor)
    raw=b''.join(chunks)
    need(pin(raw)=={k:ref[k] for k in ('bytes','sha256')},'complete input SHA and length')
    need(len(log)<1024,'bounded fixed input log')
    log.append(dict(path=str(path),**pin(raw)))
    return raw


def expand(raw):
    decoder=zlib.decompressobj(16+zlib.MAX_WBITS)
    body=decoder.decompress(raw,EXPANDED_CAP+1)
    need(len(body)<=EXPANDED_CAP and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail,'single bounded complete gzip member')
    return body


def manifest_map(rows):
    need(type(rows) is list and len(rows)<=1024,'bounded original manifest')
    result={}
    for row in rows:
        need(type(row) is dict and set(row)=={'name','bytes','sha256'} and
             type(row['name']) is str and not row['name'].startswith('/') and
             '..' not in Path(row['name']).parts and row['name'] not in result,
             'unique safe manifest paths')
        result[row['name']]=row
    return result


def bind(protocol,allowed,log):
    metadata={role:unique(read(ref,allowed,log))
              for role,ref in protocol['metadata_inputs'].items()}
    reward=manifest_map(metadata['reward_manifest'])
    pmf=manifest_map(metadata['pmf_manifest'])
    def bound(role,rows,name):
        need(rows[name]==dict(name=name,**{k:protocol['metadata_inputs'][role][k]
             for k in ('bytes','sha256')}),'metadata bound by source manifest: '+name)
    bound('reward_case_index',reward,'CASE_INDEX.json')
    bound('pmf_case_index',pmf,'CASE_INDEX.json');bound('pmf_result',pmf,'RESULT.json')
    result=metadata['pmf_result']
    need(result['complete'] is True and result['cases']==177 and result['states']==76984 and
         result['selected_role']=='e6_learned_pmf' and result['selected_members_decoded']==177 and
         result['original_payoff_strings_preserved'] is True,'complete saved own PMF export')
    for name in ('independent_members_decoded','candidate_members_decoded','joint_C_members_decoded',
                 'r3_members_decoded','world_or_graph_members_decoded','new_model_forwards','new_DP',
                 'new_LP','new_PMF','new_mean_or_CVaR_computations'):
        need(result[name]==0,'saved PMF export information boundary')
    reward_axis=metadata['reward_case_index'];pmf_axis=metadata['pmf_case_index']
    need(type(reward_axis) is list and type(pmf_axis) is list and
         len(reward_axis)==len(pmf_axis)==177,'two complete177 source axes')
    source_pins=result['metadata_inputs']
    for role in ('reward_manifest','reward_case_index'):
        need({k:source_pins[role][k] for k in ('bytes','sha256')}==
             {k:protocol['metadata_inputs'][role][k] for k in ('bytes','sha256')},
             'original reward axis cross-bound to saved PMF')
    cases=[]
    for ordinal,(reward_row,pmf_row) in enumerate(zip(reward_axis,pmf_axis)):
        prefix=f'development_{ordinal:03d}'
        need(reward_row==reward[prefix+'/OWN_SAFE_INPUTS.json.gz'] and
             pmf_row['ordinal']==ordinal and pmf_row['reward177_input']==reward_row and
             pmf_row['group']=='development177' and type(pmf_row['states']) is int and
             0<pmf_row['states']<=5461 and type(pmf_row['case_id']) is str,
             'ordered complete reward/PMF identity')
        need(pmf_row['payoff']==pmf[prefix+'_PAYOFF.json'],'saved payoff manifest identity')
        refs={}
        for role,root,row in (
                ('law',protocol['reward_root'],reward_row),
                ('parent',protocol['reward_root'],reward[prefix+'/PARENT_ACTIONS.u8']),
                ('payoff',protocol['pmf_root'],pmf_row['payoff'])):
            refs[role]=dict(path=str(Path(root)/row['name']),
                           **{k:row[k] for k in ('bytes','sha256')})
            allowed.add(refs[role]['path'])
        cases.append(dict(ordinal=ordinal,case_id=pmf_row['case_id'],group=pmf_row['group'],
            split=pmf_row['split'],states=pmf_row['states'],reward177_input=reward_row,refs=refs))
    need(len({r['case_id'] for r in cases})==177 and sum(r['states'] for r in cases)==76984,
         'complete unique own177 state axis')
    need(Counter(r['split'] for r in cases)==dict(old=1,train=16,validation=16,iid=72,ood=72),
         'original development177 split counts')
    return cases


def load_pmfs(cases,allowed,log):
    result=[]
    for case in cases:
        obj=unique(read(case['refs']['payoff'],allowed,log))
        need(obj['schema']=='hepta.saved-e6-own-root-payoff.v1' and
             all(obj[k]==case[k] for k in ('ordinal','case_id','group','split','states','reward177_input'))
             and obj['numeric_semantics_recomputed'] is False and
             obj['source']['role']=='e6_learned_pmf','exact saved own root PMF provenance')
        result.append(obj['payoff'])
    return result


def decode_law(obj,actions,case,ar):
    n=case['states']
    need(obj['schema']=='hepta.reward147.own-parent-sparse-export.v1' and obj['root']==0 and
         all(obj[k]==case[k] for k in ('ordinal','case_id','group','split','states')),
         'exact own-law source identity')
    need(len(actions)==n and pin(actions)==
         {k:obj['input_roles']['parent_actions'][k] for k in ('bytes','sha256')},
         'original parent action bytes and lineage')
    fields=('masks','canonical_parent_values','own_posterior_exact','normalized_own_edges',
            'canonical_parent_Q','canonical_advantage')
    need(all(type(obj[k]) is list and len(obj[k])==n for k in fields),'complete law axes')
    masks=obj['masks'];parent=list(actions);values=[];posterior=[];edges=[];q=[];adv=[]
    for i in range(n):
        mask=masks[i]
        need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask) and
             mask[0] and mask[4] and mask[5] and 0<=parent[i]<6 and mask[parent[i]],
             'six legal masks and original legal parent')
        value=ar.parse(obj['canonical_parent_values'][i]);values.append(value)
        p=ar.parse(obj['own_posterior_exact'][i]);need(0<=p<=1,'own posterior range');posterior.append(p)
        erow=obj['normalized_own_edges'][i];qrow=obj['canonical_parent_Q'][i]
        arow=obj['canonical_advantage'][i]
        need(all(type(row) is list and len(row)==6 for row in (erow,qrow,arow)),
             'complete per-state action axes')
        decoded_edges=[];decoded_q=[];decoded_adv=[]
        for action,legal in enumerate(mask):
            if not legal:
                need(erow[action] is None and qrow[action] is None and arow[action] is None,
                     'illegal action fields absent')
                decoded_edges.append(None);decoded_q.append(None);decoded_adv.append(None);continue
            qa=ar.parse(qrow[action]);aa=ar.parse(arow[action])
            need(ar.sub(qa,value)==aa,'exact saved action advantage')
            decoded_q.append(qa);decoded_adv.append(aa)
            if action in (0,4,5):
                need(erow[action] is None,'terminal action has no continuation edges')
                decoded_edges.append(None);continue
            row=erow[action]
            need(type(row) is list and 0<len(row)<=64,'bounded continuation edge count')
            decoded=[]
            for edge in row:
                need(type(edge) is list and len(edge)==3 and type(edge[1]) is int and i<edge[1]<n,
                     'strict forward graph topology')
                probability=ar.parse(edge[0]);fee=ar.parse(edge[2])
                need(probability>=0 and fee>=0,'nonnegative exact original edge words')
                decoded.append((probability,edge[1],fee))
            need(ar.total(row[0] for row in decoded)==1,'exact normalized edge probability')
            decoded_edges.append(decoded)
        need(decoded_q[parent[i]]==value and decoded_adv[parent[i]]==0,'exact original parent anchor')
        edges.append(decoded_edges);q.append(decoded_q);adv.append(decoded_adv)
    return dict(n=n,masks=masks,parent=parent,values=values,posterior=posterior,edges=edges,q=q,advantage=adv)


def load_law(case,allowed,log,ar):
    obj=unique(expand(read(case['refs']['law'],allowed,log)))
    actions=read(case['refs']['parent'],allowed,log)
    return decode_law(obj,actions,case,ar)
