"""Local discovery transfer. Freeze source and all arm definitions before any model pass."""
import gzip,hashlib,json,sys
from pathlib import Path
from collections import Counter
from sheet_split import canonical,check,sha,write
from r3q_spider_io import Source,SPLITS,PRIMARY,fingerprint,prior_questions
from r3q_spider_infer import Select,ARMS
from r3q_replay import model,checksum
HERE=Path(__file__).resolve().parent
NAMES=('r3q_spider_fetch.py','r3q_spider_io.py','r3q_spider_infer.py','r3q_spider_main.py',
       'r3q_spider_judge.py','R3Q_SPIDER_PLAN_ZH.md')
def protocol(a,source):
    return dict(parent=checksum(a),files={k:sha((HERE/k).read_bytes())for k in NAMES},arms=list(ARMS),
                archive=source.manifest['sha256'],members=sha(canonical(source.manifest['members'])),splits=SPLITS)
def plan(a):
    source=Source(a.corpus)
    rec=protocol(a,source)
    out=a.dest/'spider'
    out.mkdir(mode=0o700)
    key=write(out/'r3q_spider_protocol.json',rec)
    print('protocol',key,flush=True)
    return key
def predict(a,pin):
    source=Source(a.corpus)
    folder=a.dest/'spider'
    raw=(folder/'r3q_spider_protocol.json').read_bytes()
    check(pin==sha(raw)and json.loads(raw)==protocol(a,source),'protocol')
    head,child,switch,compiled=model(a,folder)
    decoder=Select(source,head,child,switch)
    known=prior_questions(a.data)
    counts={};digest=hashlib.sha256();ordered=hashlib.sha256()
    previous=set();primary=set()
    with (folder/'private_spider.gz').open('xb')as f,gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0,compresslevel=3)as out:
        for split in SPLITS:
            news=set();c=Counter()
            for k,text in source.project(split):
                ordered.update(canonical([k,text]))
                token=fingerprint(text)
                c.update(n=1,wikisql_overlap=token in known,repeated=token in news,primary_overlap=token in primary)
                news.add(token)
                proposal=decoder.memo(k,text)
                row=canonical(proposal).rstrip(b'\n')+b'\n'
                digest.update(row);out.write(row)
            previous.update(news)
            if split==PRIMARY:primary=news
            counts[split]=c
    source.close()
    rec=dict(protocol=protocol(a,source),counts=counts,distinct_questions=len(previous),projection=ordered.hexdigest(),
        tables=decoder.stats,compiled=compiled,predictions=digest.hexdigest(),clock=head.bank.details(),
        control=head.hia.details(),accumulator=child.vm.details())
    sig=write(folder/'r3q_spider_seal.json',rec)
    print('predicted',sig,decoder.stats,counts[PRIMARY],flush=True)
    return sig
