"""Question forms alone. No row IDs, chronology, rewrites, references or per-case order."""
from pathlib import Path
from collections import defaultdict
import sys,json,re,hashlib,unicodedata
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_path'))
from graph import words,key,pack,sha
STOP=set("""can could describe do does explain find for from give have has head how i identify in is leader let list may me minister my name nation nationality of on person please premier president prime provide tell that the their this to what when where which who whom whose will would you your country's country city government state official company was since party whom office chief executive officer currently current national chancellor holds at while serves holds head title appoint appointed lives born speaks serves did played sport place as so answer""".split())
PARTS=set('de da du del della dal von di der das la le van den dos el al and of y do bin ibn'.split())
def extract(q):
    tokens=re.findall(r"[^\W_]+(?:[-’'][^\W_]+)*|[,!?():;]",q)
    result=[]
    for i,token in enumerate(tokens):
        if i and tokens[i-1] not in ',!?():;' and tokens[i-1][0].isupper() and tokens[i-1].casefold() not in STOP:continue
        if not token[0].isupper() or token.casefold() in STOP:continue
        j=i+1
        while j<len(tokens):
            t=tokens[j]
            if t[:1].isupper() and t.casefold() not in STOP or t[0].isdigit():
                j+=1
            elif t in PARTS and j+1<len(tokens) and tokens[j+1][0].isupper() and tokens[j+1].casefold() not in STOP:
                j+=1
            else:break
        label=re.sub(r"[’']s$",'',' '.join(tokens[i:j]))
        if words(label) and len(label)>2:result.append(label)
    return result
def vocab(questions):
    by=defaultdict(set)
    for q in questions:
        for y in extract(q):
            by[key(y)].add(y)
    return [min(by[k],key=lambda x:(len(x),x)) for k in sorted(by)]
if __name__=='__main__':
    q=json.loads(Path(sys.argv[1]).read_bytes())
    x=vocab(q)
    print(len(x),sha(pack(x)))
    s='\n'.join(f'{i}\t{y}' for i,y in enumerate(x))+'\n'
    p=Path(sys.argv[2])
    if p.exists():assert p.read_text()==s
    else:
        with p.open('x') as f:f.write(s)
