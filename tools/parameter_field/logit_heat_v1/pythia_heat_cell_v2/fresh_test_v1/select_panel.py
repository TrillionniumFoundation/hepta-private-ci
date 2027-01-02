"""Outcome-blind held-out roster selection. Caller freezes candidates first."""
import hashlib
import json
from pathlib import Path
import numpy as np


class SelectionFailure(ValueError):
    def __init__(self,message,receipt):
        super().__init__(message)
        self.receipt = receipt


def token_hash(values):
    return hashlib.sha256(np.asarray(values,dtype='<i8').tobytes()).hexdigest()


def select_panel(texts,encode,exclusions,count=32,max_tokens=4000000):
    old = {name:set(exclusions[name]) for name in ('article_sha256','prefix64_sha256','prefix128_sha256','tokens129_sha256')}
    selected,seen_articles,seen_prefixes = [],set(),set()
    receipt = {'schema':'hepta.pythia-train-origin-held-out.roster.v1','status':'started','requested_articles':count,
               'source_article_count':len(texts),'tokenizer_calls':0,'tokenizer_output_tokens':0,'trace':[],
               'selected':[],'model_calls_before_roster_freeze':0,'quality_based_selection':False,
               'token_identity_checks_include_next_token':True}
    for index,text in enumerate(texts):
        article_bytes = text.encode('utf-8')
        if len(article_bytes)>16777216:
            raise SelectionFailure('article byte budget',receipt)
        article_hash = hashlib.sha256(article_bytes).hexdigest()
        trace = {'article_index':index,'article_sha256':article_hash}
        receipt['trace'].append(trace)
        if article_hash in old['article_sha256']:
            trace['outcome'] = 'old_article_excluded'
            continue
        if article_hash in seen_articles:
            trace['outcome'] = 'selected_article_duplicate_excluded'
            continue
        values = np.asarray(encode(text))
        if values.ndim!=1 or values.dtype.kind not in 'iu' or np.any(values<0) or np.any(values>=50304):
            raise SelectionFailure('tokenizer integer vocabulary domain',receipt)
        receipt['tokenizer_calls'] += 1
        receipt['tokenizer_output_tokens'] += len(values)
        if receipt['tokenizer_output_tokens']>max_tokens:
            raise SelectionFailure('tokenizer output budget',receipt)
        trace['token_count'] = len(values)
        if len(values)<129:
            trace['outcome'] = 'short_article_excluded'
            continue
        identities = {'article_sha256':article_hash,'prefix64_sha256':token_hash(values[:64]),
                      'prefix128_sha256':token_hash(values[:128]),'tokens129_sha256':token_hash(values[:129])}
        overlap = [name for name,value in identities.items() if value in old[name]]
        trace.update(identities)
        if overlap:
            trace.update(outcome='old_token_identity_excluded',overlap_fields=overlap)
            continue
        if identities['prefix64_sha256'] in seen_prefixes:
            trace['outcome'] = 'selected_prefix_duplicate_excluded'
            continue
        trace['outcome'] = 'selected'
        selected.append({'article_index':index,'tokens':np.asarray(values[:129],dtype='<i8')})
        receipt['selected'].append({'panel_article_index':len(selected)-1,'article_index':index,
                                    'token_count':len(values),**identities})
        seen_articles.add(article_hash)
        seen_prefixes.add(identities['prefix64_sha256'])
        if len(selected)==count:
            break
    if len(selected)!=count:
        receipt.update(status='failed_insufficient_unexposed_articles',selected_articles=len(selected))
        raise SelectionFailure('insufficient eligible articles; no count change/redraw',receipt)
    receipt.update(status='completed_roster_only',selected_articles=len(selected))
    return selected,receipt


def save_roster(selected,receipt,directory):
    directory = Path(directory)
    directory.mkdir(parents=True,exist_ok=False)
    tokens = np.stack([row['tokens'] for row in selected]).astype('<i8')
    np.save(directory/'tokens129.npy',tokens,allow_pickle=False)
    receipt = dict(receipt)
    receipt['tokens_file_sha256'] = hashlib.sha256((directory/'tokens129.npy').read_bytes()).hexdigest()
    (directory/'ROSTER.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    return {'roster_sha256':hashlib.sha256((directory/'ROSTER.json').read_bytes()).hexdigest(),
            'tokens_sha256':receipt['tokens_file_sha256']}
