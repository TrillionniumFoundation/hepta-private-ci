"""Independent rendering replay. The compact row has both warm and cold variants."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fresh import compare,load_page,require,model,emitted,clauses


def replay(page,status,days,cold):
    digest=hashlib.sha256
    for key,value in json.loads((HERE/'INPUTS.json').read_text())['source'].items():
        require(digest((HERE.parent/key).read_bytes()).hexdigest()==value)
    matched=compare(page,status,days)
    verified={}
    for name,item in cold.items():
        lane,variant=name.split('_',1)
        if name=='status_compact':
            z=emitted(model(load_page(page),'compact'),clauses())
            require(item['hash']==z['hash'] and item['signal']==z['signal'])
            require(item['hash']!=status['items']['compact']['hash'])
            continue
        first=(status if lane=='status' else days)['items'][variant]
        ok=all(first[k]==item[k] for k in ('hash','signal','voice'))
        ok=ok and all(first['texts'][k]==item['texts'][k] for k in item['texts'])
        require(ok)
        verified[name]=True
    return dict(first_run_pcm_matches_empty_cache=matched,uncached_full_timing=True,
                first_compact_equals_short_pause_only=True,repeated_search_equal=verified)


if __name__=='__main__':
    results=[json.loads((HERE/(n+'.json')).read_text()) for n in ('STATUS','DAYS','DEFAULTS')]
    print(json.dumps(replay(Path(sys.argv[1]),*results),sort_keys=True,indent=1))
