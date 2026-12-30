"""OpenPI v1 label-free projection. Stdlib. Never opens answer files."""
from pathlib import Path
from collections import defaultdict,Counter
import re,os,secrets,hashlib,json,unicodedata,argparse
from urllib.parse import unquote
REV="90acda8957e232decad40c41d86af79800bdd68e"
TREE="fc55208f4d1beba246646f781a917a986a6058fd"
BASE='https://raw.githubusercontent.com/allenai/openpi-dataset/'+REV+'/'
# Author Git blob OIDs and byte lengths pin the unobserved references.
Q={'train':('08ff1889f5753d543951c1ab579acf2ed209d50f',2193664),
   'dev':('7dc2daf1db277fdf3973dfc87e6ea3211af2305f',182188),
   'test':('5af1c00100b54ef4b5b7bd03aad82737311d8d34',389812)}
A={'train':('ffefc73375d79d7c3715aeaf3bafc9421b8c2f79',5108910),
   'dev':('fb53675df61a68552acf23d2477e568355ec2dc4',378054),
   'test':('0927db6b5a9e2143572f2056a63697c0f5ba96ca',905864)}
SAFE={'home and garden','hobbies and crafts','food and entertaining'}
# Only ordinary household, food-serving, writing, textile and craft contexts.
ALLOW=re.compile(r'\b(?:paper|letter|card|book|craft|origami|draw|paint|fabric|cloth|sew|stitch|knit|yarn|crochet|fold|decorate|decoration|decorat\w+|color|flower|furniture|desk|table|cabinet|chair|sofa|couch|shelf|shelves|bed|room|door|home|house|wall|floor|window|drawer|carpet|curtain|laundry|closet|luggage|travel|shirt|towel|garden|pot|plants?|soil|seeds?|leaves|water|clothes|photo|decor|toy|game|bag|shoe|box|blanket|basket|bowl|kitchen|spoon|plate|dish\w*|food|recipe|meal|sauce|bake\w*|cup|bread|flour|sugar|chocolate|coffee|tea|juice|salad|vegetable\w*|fruit\w*|cake\w*|butter|rice|pasta|cookie\w*|dessert|milk|cheese|salt|egg\w*|organize|storage|suitcase|box|pillow)\b')
BLOCK=re.compile(
 r'\b(?:medic\w*|doctor\w*|hospital\w*|therap\w*|health\w*|injur\w*|treat\w*|symptom\w*|allerg\w*|stomach\w*|drug\w*|dose\w*|heal\w*|dent\w*|tooth\w*|teeth|surger\w*|pregnan\w*|skin\w*|mouth\w*|eye\w*|ear\w*|nose\w*|headache\w*|blood\w*|wound\w*|pain\w*|disease\w*|infect\w*|baby|babies|infant\w*|child\w*|kid\w*|sexual\w*|nude\w*|self harm|suicid\w*|'
 r'virus\w*|viral|bacter\w*|microb\w*|toxin\w*|poison\w*|contamina\w*|gene\w*|dna|rna|fung\w*|cultu\w*|ferment\w*|mold\w*|mould\w*|venom\w*|insect\w*|pest\w*|parasit\w*|antibiotic\w*|decompos\w*|disinfect\w*|steriliz\w*|yeast\w*|pathogen\w*|vaccine\w*|botul\w*|animal\w*|rats?|mice|rodent\w*|trap\w*|'
 r'gun\w*|weapon\w*|bomb\w*|expl\w*|fire\w*|shoot\w*|kill\w*|hunt\w*|rifle\w*|sword\w*|knife|knives|blade\w*|razor\w*|power tool\w*|saw\w*|drill\w*|machin\w*|electr\w*|battery|batteries|wire\w*|solder\w*|weld\w*|torch\w*|fuse\w*|burn\w*|flam\w*|gas\w*|fuel\w*|danger\w*|hazard\w*|pressure\w*|sharp\w*|'
 r'toxic\w*|chemic\w*|acid\w*|solvent\w*|alcohol\w*|liquor\w*|tobacco\w*|nicotine\w*|beer\w*|wine\w*|smok\w*|beer|bleach\w*|ammonia\w*|pesticid\w*|herbicid\w*|fertili\w*|hydrogen\w*|chlor\w*|cannab\w*|marijuana\w*|hydropon\w*|'
 r'gunpowder|nuclear|radioactiv\w*|hack\w*|password\w*|wallet\w*|financial\w*|credit\w*|bank\w*|account\w*|tax\w*|money|privacy|internet|computer|download\w*|websit\w*|email\w*|car|vehicle\w*|brake\w*|truck\w*|train|driver\w*|lawyer\w*|legal\w*|license\w*)\b')
WORD=re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
def need(flag,label):
    if not flag:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':')).encode('utf8')+b'\n'
def write(p,b):
    with p.open('xb')as f:f.write(b)
    return dict(sha256=sha(b),bytes=len(b))
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def source(root,split,answers=False):
    kind='answers'if answers else 'question'
    p=Path('data/gold')/split/('id_'+kind+'_metadata.jsonl')
    raw=(root/p).read_bytes()
    oid,n=(A if answers else Q)[split]
    need(len(raw)==n and hashlib.sha1(b'blob '+str(n).encode()+b'\0'+raw).hexdigest()==oid,'author blob')
    return raw
def spans(queries):
    out={}
    for t,s in enumerate(queries,1):
        text=norm(s);words=list(WORD.finditer(text))
        for i,m in enumerate(words):
            for j in range(i,min(i+3,len(words))):
                if j>i and not text[words[j-1].end():words[j].start()].isspace():break
                out.setdefault(text[m.start():words[j].end()],t)
    return out

def allow(topic,url,ss):
    if norm(topic)not in SAFE:return False
    title=unquote(norm(url)).replace('-',' ').replace('_',' ')
    text=norm(' '.join([title,*ss]))
    return bool(ALLOW.search(text))and not BLOCK.search(text) and not re.search(r'@[a-z]|https?://|www\.|[0-9]{6,}',norm(' '.join(ss)))
def pages(root,split):
    cases=defaultdict(list);c=Counter();ids=set()
    for line in source(root,split).splitlines():
        d=json.loads(line);item=d['question_metadata'];uid=d['id']
        need(uid not in ids,'repeated step ID');ids.add(uid)
        c['steps']+=1
        if not set(('url','step_id','topic','query'))<=set(item):
            c['incomplete_metadata']+=1;continue
        url=norm(item['url']);step=str(item['step_id'])
        cases[url].append((int(step)if step.isdigit()else -1,uid,item['topic'],item['query']))
    visible={};all_pages=set(cases)
    for url,values in cases.items():
        values.sort()
        if not url or len(values)<2 or [v[0]for v in values]!=list(range(1,len(values)+1)):
            c['shape_excluded']+=1;continue
        if len({v[2]for v in values})!=1 or norm(values[0][2])not in SAFE:
            c['topic_excluded']+=1;continue
        ss=[v[3]for v in values]
        if not all(type(z)is str and z.strip()for z in ss):
            c['shape_excluded']+=1;continue
        if not allow(values[0][2],url,ss):
            c['word_excluded']+=1;continue
        if not spans(ss):c['shape_excluded']+=1;continue
        visible[url]=([v[1]for v in values],ss)
    c['pages_with_id']=len(cases)
    return visible,all_pages,c

def tag(split,key):
    need(split in ('dev','test')and len(key)==32,'order scope')
    return b'openpi-hepta-locations-v1\0'+split.encode()+b'\0'+key
def project(root,split,key):
    d,_,counts=pages(root,split)
    used=set()
    for previous in (('train',)if split=='dev'else ('train','dev')):
        _,seen,_=pages(root,previous)
        used.update(seen)
    records=[];prefix=tag(split,key)
    for url,(ids,ss)in d.items():
        if url in used:counts['prior_page']+=1;continue
        v=spans(ss)
        row=dict(sentence_texts=ss,participants=list(v))
        records.append((sha(prefix+url.encode()),ids,row,tuple(v.values())))
        counts['pages']+=1;counts['visible_steps']+=len(ss);counts['slots']+=len(v)
        counts['post_cells']+=len(v)*len(ss)
    records.sort()
    return records,dict(counts)
def prepare(root,split,target,key=None):
    need(not target.exists(),'destination exists')
    if key is None:key=secrets.token_bytes(32)
    items,counters=project(root,split,key)
    target.mkdir(mode=0o700)
    raw=b''.join(dump(row)for _,_,row,_ in items)
    write(target/'order.key',key)
    rec=dict(revision=REV,split=split,questions=Q[split],answers=A[split],projection=write(target/'input.jsonl',raw),
             counts=counters,order_commit=sha(tag(split,key)),script=sha(Path(__file__).read_bytes()))
    write(target/'identity.json',dump(rec))
    return rec
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path);p.add_argument('split',choices=['dev','test']);p.add_argument('target',type=Path)
    p.add_argument('--order-key',type=Path)
    args=p.parse_args();os.umask(0o077)
    print(json.dumps(prepare(args.source,args.split,args.target,args.order_key.read_bytes()if args.order_key else None)))
