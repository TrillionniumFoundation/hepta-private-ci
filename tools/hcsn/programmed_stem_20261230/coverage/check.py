"""Verify the public text-coverage receipt without retaining any document bodies."""
import csv,hashlib,json
from io import StringIO
from pathlib import Path
from collections import Counter
import catalogue
HERE=Path(__file__).resolve().parent

def check(ok):
    if not ok:
        raise ValueError('inconsistent coverage receipt')

def verify():
    d=catalogue.manifest()
    stats=json.loads((HERE/'COUNTS.json').read_bytes())
    check(stats['patterns']==catalogue.TOPICS and not stats['not_retrieved'] and not stats['missing'])
    pieces=[]
    for part in sorted(HERE.glob('CORPUS_*.tsv')):
        raw=part.read_text()
        hdr,body=raw.split('\n',1)
        check(hdr=='git_blob\tbytes\ttopics')
        pieces.append(body)
    table=hdr+'\n'+''.join(pieces)
    check(stats['table_sha256']==hashlib.sha256(table.encode()).hexdigest())
    rows=list(csv.DictReader(StringIO(table),delimiter='\t'))
    check([r['git_blob'] for r in rows]==sorted(d))
    check(len(rows)==stats['matched_sha1_and_utf8']==stats['indexed'])
    check(sum(int(r['bytes']) for r in rows)==stats['bytes'])
    topic=Counter()
    joint=Counter()
    hits=[]
    self_docs=0
    for r in rows:
        tags=r['topics'].split(',') if r['topics'] else []
        check(tags==[k for k in catalogue.TOPICS if k in tags])
        topic.update(tags)
        for i,k in enumerate(tags):
            joint.update(k+'+'+t for t in tags[i+1:])
        if {'direct','theta','field','rsi','neuron_cell'}<=set(tags):
            hits.append([r['git_blob'],*d[r['git_blob']]])
        self_docs+=int('programmed_stem_20261230/' in d[r['git_blob']][1])
    check(topic==stats['topics'] and joint==stats['pairwise'])
    return dict(rows=len(rows),no_match=sum(not x['topics'] for x in rows),
        first_path_in_this_project=self_docs,direct_theta_field_rsi_cell=hits)

if __name__=='__main__':
    print(json.dumps(verify(),indent=1,sort_keys=True))
