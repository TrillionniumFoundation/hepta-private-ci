"""Direct-weight role activation. No gold labels as model inputs."""
from collections import defaultdict,Counter
from pathlib import Path
import hashlib,sys,json,re
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'circuit_edit'))
from edit import levels,THRESHOLD,Q
PINS=json.loads((HERE/'PINS.json').read_bytes())
ROLES=('in','from','to','of','other')
MODES=('frozen','manual','raw','frequency','hint','local','once','isolated','share',
       'direct','guard','guard_direct','narrow')
SEEDS=dict(zh='美國 日本 中國 臺灣 台灣 北京 臺北 台北 香港',pt='Portugal Lisboa Porto Brasil São_Paulo Rio_de_Janeiro')
MORE=dict(zh='英國 德國 法國 加拿大 澳洲 澳大利亞 西班牙 歐洲 義大利 韓國 南韓 越南 印度 泰國 俄羅斯 新加坡 馬來西亞 新北 高雄 臺中 台中 台南 臺南 桃園 上海 南京 東京 倫敦 巴黎 加州 紐約 首爾 大阪 京都',
pt='França Espanha Inglaterra Alemanha Itália Rússia China Japão Argentina México Chile Austrália Canadá Índia África Europa América Ásia Angola Moçambique Macau Coimbra Faro Aveiro Braga Cascais Madrid Paris Londres Washington Nova_Iorque Brasília Bahia Minas_Gerais Pernambuco Porto_Alegre')
CUES={
'zh':[
'在 位於 位于 座落於 座落于 坐落於 坐落于 地處 地处 設於 設在 设于 駐 驻 住在 境內',
'來自 来自 自 從 从 源自 出生於 生於 出生于 生于 籍貫',
'到 到達 到达 抵達 抵达 遷至 迁至 前往 去 赴 至 通往 遷往 返回 移居',
'於 于 屬於 属于 屬 属 為 为 和 與 与 及 的'],
'pt':['em no na nos nas situado situada localizado localizada',
      'desde vindo vinda oriundo oriunda proveniente',
      'para até rumo ao à aos às',
      'de do da dos das entre por pelo pela e ou contra']}
CUE={lang:{word:ROLES[i] for i,line in enumerate(rows) for word in line.split()} for lang,rows in CUES.items()}
GEO='國国州省市郡縣县區区鄉鄕乡鎮镇村島岛洲山河湖江港灣湾海城寨谷'
ZHEX=set('全國 全国 美國人 中国人 中國人 各國 敵國 戰國 民國 帝國 英國人 日本人 外國 地區 市區 社區 國家 世界 其中 這個 當時 此後 当时 之後 之前 方面 目前 本市 本國 他們 時期 時間 期間 國內 香港人 城市 之中 境內 交通 路線 同時 自己 其他 有關 此時 這裡 該地 現在 開始 成為 因此'.split())
PTEX=set('A As Os O Um Uns Uma Para Aos Em No Na Mas De Do Da E Que Foi Não Como Por Já Se Segundo Entre Este Esta Esse Ao Até Há Era São Governo Estado Ministério Presidente Ministro Partido Assembleia Comissão Câmara Conselho República Dr Sr Sra Ainda Assim Por Também Após Só Ontem Amanhã Hoje Agora'.casefold().split())
def pack(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def sha(data):return hashlib.sha256(data).hexdigest()
def key(s):return sha(s.encode())
def normalized(words):return ' '.join(w.casefold() for w in words)
def names(lang,manual=False):
    text=SEEDS[lang]+(' '+MORE[lang] if manual else '')
    return {s.replace('_',' ').casefold() for s in text.split()}
def context(lang,row,i):
    if i<=0:return 'other'
    p=row[i-1].casefold()
    if lang=='pt' and i>1 and p in ('a','o','as','os'):p=row[i-2].casefold()
    return CUE[lang].get(p,'other')
def shape(lang,s):
    if lang=='zh':return len(s)>=2 and s[-1] in GEO and s not in ZHEX
    return s.startswith(('são ','santo ','santa ','rio ','vila ','nova ','porto ')) or s.endswith(('lândia','burgo','ville','ópolis','eira do mar'))
def cap(w):return bool(w and w[0].isupper() and len(w)>1 and all(c.isalpha() or c in "-'" for c in w))
def frames(lang,row):
    i=0
    while i<len(row):
        w=row[i]
        j=i+1
        if lang=='zh':
            if not re.fullmatch('[\u3400-\u9fff]{2,7}',w) or w in ZHEX:
                i+=1
                continue
            if j<len(row) and len(row[j])==1 and row[j] in GEO:j+=1
            s=''.join(row[i:j])
        else:
            if not cap(w) or (w.casefold() in PTEX and w!='São'):
                i+=1
                continue
            while j<len(row) and j-i<5:
                if cap(row[j]) and row[j].casefold() not in PTEX:j+=1
                elif j+1<len(row) and j-i<4 and row[j] in ('de','da','do','das','dos') and cap(row[j+1]) and row[j+1].casefold() not in PTEX:
                    j+=2
                else:break
            s=normalized(row[i:j])
        yield i,j,context(lang,row,i),s
        i=j
def visible(lang,source):
    return [(i,j,r,key(s),shape(lang,s)) for i,j,r,s in frames(lang,source)]
def read(lang,rows,mode,bank):
    for u,row in enumerate(rows):
        for i,j,r,s,g in row:
            if mode=='raw' or bank[mode].get(s,{}).get(r,0)>=THRESHOLD:
                yield u,i,j,r

class Circuit:
    def __init__(self,lang,rows):
        self.lang=lang
        self.ticks,self.calls=levels()
        assert self.ticks==[0,25823,51646]
        self.seed=names(lang)
        self.manual=names(lang,True)
        self.channels={}
        self.index=defaultdict(set)
        self.facts=defaultdict(lambda:defaultdict(set))
        self.doc={}
        self.typed={}
        self.occ=0
        seen=set()
        for u,row in enumerate(rows):
            h=tuple(w.casefold() for w in row)
            if h in seen:continue
            seen.add(h)
            terms=set()
            for i,j,r,s in frames(lang,row):
                terms.add((r,s))
                self.index[s].add(u)
                self.facts[s][r].add(u)
                self.occ+=1
            if terms:
                self.doc[u]={s for r,s in terms}
                self.typed[u]=terms
        self.n=len(rows)
        self.unique=len(seen)
        self.eligible=self.filter()
    def strong(self,x,deleted=None):
        d=self.facts[x]
        on=d.get('in',set())-{deleted}
        here=on|d.get('from',set())|d.get('to',set())
        here.discard(deleted)
        return bool((on and len(here)>=2) or (here and shape(self.lang,x)))
    def filter(self):
        return {s for s in self.index if self.strong(s)}
    def first(self,typed):
        return {(r,s) for s in self.seed for r in ROLES} if typed else set(self.seed)
    def expand(self,guard=False,typed=False,once=False):
        # Each newly enabled vertex activates each of its incident facts at most once.
        hyper=self.typed if typed else self.doc
        active=self.first(typed)
        post=defaultdict(set)
        for u,line in hyper.items():
            for k in line:post[k].add(u)
        frontier=sorted(active)
        hit=set()
        votes=defaultdict(list)
        patches=[]
        layers=[]
        while frontier:
            proposed=set()
            for k in frontier:
                for u in sorted(post.get(k,set())-hit):
                    hit.add(u)
                    for v in sorted(hyper[u]-active):
                        if guard and v not in self.eligible:continue
                        votes[v].append((u,k))
                        if self.ticks[min(len(votes[v]),2)]>=THRESHOLD:proposed.add(v)
            if not proposed:break
            frontier=sorted(proposed)
            patches.extend((k,tuple(votes[k][:2])) for k in frontier)
            active.update(frontier)
            layers.append(len(frontier))
            if once:break
        old=active.copy()
        for k,witness in reversed(patches):
            old.remove(k)
            assert len({u for u,q in witness})==2
            assert all(q in old and k in hyper[u] and q in hyper[u] for u,q in witness)
        assert old==self.first(typed)
        return active,patches,dict(layers=layers,undone=len(patches),restored=True)
    def direct(self,guard=False,deleted=None,typed=False,once=False):
        # Independent threshold solver over complete documents and immutable seed set.
        y=self.first(typed)
        hyper=self.typed if typed else self.doc
        while True:
            tally=Counter()
            for u,row in hyper.items():
                if u!=deleted and row&y:tally.update(row-y)
            add={s for s,n in tally.items() if n>=2 and (not guard or self.strong(s,deleted))}
            if not add:return y
            y=y|add
            if once:return y
    def export(self,verts,typed=False,narrow=False,manual=False,flat=False):
        bank=defaultdict(dict)
        for r,v in (verts if typed else ((r,s) for r in ROLES for s in verts)):
            if narrow and v not in self.seed and r not in ROLES[:3] and not shape(self.lang,v):continue
            bank[key(v)][r]=Q if v in self.seed or manual or flat else self.ticks[2]
        return dict(bank)
    def build(self):
        frequent={k for k,v in self.index.items() if len(v)>=2}
        arms=dict(frozen=self.export(self.seed),manual=self.export(self.manual,manual=True),
            frequency=self.export(self.seed|frequent,flat=True),raw={},
            hint=self.export(self.seed|self.eligible,flat=True),
            local=self.export(self.seed|(frequent&self.eligible),flat=True))
        logs={}
        repairs={}
        for name,guard,typed,once in [('once',False,False,True),('isolated',False,True,False),
                    ('share',False,False,False),('guard',True,False,False)]:
            active,patches,logs[name]=self.expand(guard,typed,once)
            direct=self.direct(guard,typed=typed,once=once)
            assert active==direct
            arms[name]=self.export(active,typed)
            if name=='share':arms['direct']=self.export(direct,flat=True)
            if name=='guard':
                arms['guard_direct']=self.export(direct,flat=True)
                arms['narrow']=self.export(active,narrow=True)
            if name in ('share','guard'):
                repairs[name]=self.repair(active,patches,guard)
        assert set(arms)==set(MODES)
        return arms,dict(n=self.n,unique=self.unique,groups=len(self.doc),occurrences=self.occ,
               distinct=len(self.index),eligible=len(self.eligible),levels=self.ticks,calls=self.calls,
               roles={k:sum(map(len,v.values())) for k,v in arms.items()},logs=logs,repairs=repairs)
    def repair(self,active,patches,guard):
        children=defaultdict(set)
        roots=defaultdict(set)
        for v,w in patches:
            for u,k in w:
                roots[u].add(v)
                children[k].add(v)
            if guard:
                for u in self.index[v]:
                    if not self.strong(v,u):roots[u].add(v)
        affected=sorted(roots)
        if not guard:affected=affected[:64]
        tests=sorted(set(affected)|set(sorted(self.doc)[:16]))
        stats=Counter()
        for dropped in tests:
            region=roots.get(dropped,set()).copy()
            stack=list(region)
            while stack:
                v=stack.pop()
                for w in children[v]-region:
                    region.add(w)
                    stack.append(w)
            local=active-region
            while True:
                add=set()
                for v in region-local:
                    if guard and not self.strong(v,dropped):continue
                    n=sum(bool(self.doc[u]&local) for u in self.index[v] if u!=dropped)
                    if n>=2:add.add(v)
                if not add:break
                local=local|add
            assert local==self.direct(guard,deleted=dropped)
            stats['tested']+=1
            stats['candidate_region']+=len(region)
            stats['full_size']+=len(active)
            stats['changed']+=int(active!=local)
            stats['lost_total']+=len(active-local)
            stats['max_lost']=max(stats['max_lost'],len(active-local))
        return dict(possibly_affected=len(roots),**stats)
