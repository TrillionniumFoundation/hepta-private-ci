"""Explicit quantity roles. Unknown lexical residues are a hard veto."""
import re
from mobile_next_nl_text import norm
from mobile_next_nlx_text import analyze as second,PROTECTED,DANGER

# Recognized scope words are mapped before the original lexicon. There is no
# general "unknown word in an inventory request" exception in this version.
CHANGES=(
    (r'这一站|这个站点','站点'),
    (r'刚盘完|刚盘点完','现在'),
    (r'在库数','库存数'),
    (r'库存里','库存'),
    (r'领走了|刚出库了|已发走|发货了','出库'),
    (r'入库了|到货了|刚到货','入库'),
    (r'另存的',''),
    (r'那边|这边|这笔|刚刚|往(?=[上下]调)|也(?=算上)|账(?=改)|(?<=件)整|就行',''),
    (r'只动库存|只调库存','调整库存'),
    (r'\b(sume|sumen)\s+(?=[a-z0-9]+.*\bentre\s+(?:el\s+)?(?:inventario|stock)\b)','sea '),
    (r'\b(sumalos|sumalas|sumelo|sumela|sumeles|sumenlos|sumenlas)\b','suma'),
    (r'\bacaban de llegar\b',''),
    (r'\b(we|i|that|those|these|them|has|had|figure|happen|comes)\b',''),
    (r'\b(changing|adjusting)\b','adjust'),
    (r'\bcounting\b','including'),
    (r'\b(para que|haya|tiene que|cuadre|lo|hay|tenga|han)\b',''),
    (r'\bregistralas\b','registra'),
)
PLUS=re.compile(r'\b(?:another|additional|extra|more|otras|otros|adicionales|mas)\b|多记|再添|再加')
LESS=re.compile(r'\b(?:fewer|less|menos)\b|少记')
EXACT=re.compile(r'\b(?:precisely|exactly|exactamente|precisamente)\b|恰好|正好|准确')
BLOCK=re.compile(r'\b(?:unclear|unsure|maybe|roughly|before|unless|wouldnt|jamas|nunca|quiza|aproximadamente)\b|'
                 r'是不是|不要|无法|大约|假若|请问|等到|之前|未确认')


def analyze(q,screen):
    text=norm(q)
    unsafe=bool(BLOCK.search(text))
    text=re.sub(r'\b(inventario|stock|existencias)\s+mas\s+(la\s+)?reservas?\b',' total reserva ',text)
    # Keep the comparative relation even when its surface words disappear.
    pos,neg,absolute=(int(bool(rx.search(text))) for rx in (PLUS,LESS,EXACT))
    conflict=bool((pos and neg) or (absolute and (pos or neg)))
    # A movement verb has independent evidence for the same direction.
    incoming=bool(re.search(r'\bcame in\b|\bentrado\b|\breceived\b',text))
    outgoing=bool(re.search(r'\bshipped\b|\bwent out\b',text))
    if (incoming and neg) or (outgoing and pos) or (incoming and outgoing):
        conflict=True
    if re.search(r'\b(?:increase|decrease|aumenta|reduce)\b.*(?:\bto\b|\bhasta\b)',text):
        conflict|=bool(pos or neg)
    text=text.replace('多记','记录').replace('少记','记录')
    text=text.replace('再添','添').replace('再加','加')
    text=PLUS.sub(' ',LESS.sub(' ',EXACT.sub(' ',text)))
    text=text.replace('记录','记为')
    if incoming or outgoing:
        # Restrict this rewrite to the explicitly represented receipt/dispatch lexemes.
        text=re.sub(r'\b(?:came in|entrado|received|shipped|went out)\b','',text)
        text=re.sub(r'\b(?:put|registra|registralas|registralos|record)\b','add' if incoming else 'subtract',text)
    for pattern,replacement in CHANGES:
        text=re.sub(pattern,replacement,text)
    for pattern,replacement in PROTECTED:
        text=re.sub(pattern,replacement,text)
    if not text.strip() or len(text)>240:
        return [0]*7+[1]*7,-1,0
    bad=unsafe or bool(DANGER.search(text))
    f,i,n=second(text,screen)
    # Re-check against the strict vocabulary, regardless of any softer prior branch.
    from mobile_next_nl_text import analyze as strict
    original,a,b=strict(text,screen)
    if (a,b)!=(i,n):
        bad=True
    default,plus,minus,total,endpoint=f[:5]
    if (pos and minus) or (neg and plus) or ((pos or neg) and (total or endpoint)):
        conflict=True
    if (pos or neg) and not (default or plus or minus):
        conflict=True
    primary=[int(not total and (default or endpoint)),int(not total and not endpoint and plus),
             int(not total and not endpoint and minus),total]
    veto=f[5:12]
    veto[2]=int(veto[2] or bad)
    veto[3]=int(original[8] or f[8])
    veto[6]=int(veto[6] or conflict or sum(primary)!=1)
    return primary+[pos,neg,absolute]+veto,i,n
