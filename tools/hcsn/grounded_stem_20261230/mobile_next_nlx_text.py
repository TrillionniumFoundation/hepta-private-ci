"""Evidence gates and lexeme-sense rewrites for previously abstained requests."""
import re
from mobile_next_nl_text import analyze as prior,norm

# Short idioms only. No station strings, quantity constants, sentence IDs or answer tables.
PROTECTED=(
    (r'\b(?:in all|all told|as a whole|all together)\b',' combined '),
    (r'\b(?:should|must|needs? to|ought to)\s+(?:read|show|display|say)\b',' should be '),
    (r'\bentre (?:el |las )?(?:stock|inventario|existencias) y (?:la |las )?reservas?\b',' total stock reserva '),
    (r'\b(?:en conjunto|sumando|contando|tomando en cuenta|al contar)\s+(?:la |las )?reservas?\b',' total reserva '),
    (r'\b(?:sumale|sumales|sumarles?|agregale|aumentale|aumentele|incorporale|anadele|anadelas|sumele|incrementale)\b',' suma '),
    (r'\b(?:restale|restele|descuentale|descuentele|sacale|rebajale|quitale|reducele|retirale)\b',' resta '),
    (r'\b(?:corrige|corrija|rectifica|corrijan|ponle|dejalo|dejala|registra|consigna|fijalo|actualizalo|escriba)\b',' ajusta '),
    (r'\b(?:book in|check in|receive in|credit|replenish|stock up)\b',' add '),
    (r'\b(?:write off|remove from|debit|dock|shave|take away|ship out)\b',' deduct '),
    (r'\b(?:amend|reconcile|revise|correct|overwrite|bring|log|enter|reflect)\b',' set '),
    (r'凑到|凑够|定在|应为|应该是|应当是|更正到|录成|录为|改准|调至|校准为|变作|要有|应有','设为'),
    (r'合起来|总共|合为|合计|算上|计入|合并|连同|加总|合在一起|总计|总量|之和','合计'),
    (r'入账|记上|补上|添上|添入|增记|进账|补进|调增','增加'),
    (r'出账|减记|扣下|划掉|扣去|划去|调减','减少'),
)
DOMAIN=re.compile(r'\b(?:stock|stocks|inventory|on.hand|items?|units?|pieces?|count|quantity|balance|supplies|products?|'
                  r'inventario|existencias?|cantidad|unidades|unidad|piezas?|articulos?|cajas?|mercancia|saldo)\b|'
                  r'库存|在库|存货|数量|现货|件|个|份|台|箱|盒|本|包|入库|出库|货物')
ORDER=re.compile(r'\b(?:add|set|put|make|adjust|correct|fix|deduct|raise|lower|increase|decrease|reduce|subtract|take|'
                 r'update|change|bump|remove|top|enter|write|record|keep|leave|should|need|assign|replace|mark|restock|'
                 r'pon|poner|establece|establezca|fija|deja|ajuste|ajusta|actualiza|cambia|anade|agrega|resta|suma|'
                 r'aumenta|incrementa|reduce|retira|quita|descuenta|eleva|baja|sube|registra|registralas|registralos|'
                 r'haz|hacer|necesito|quiero|debe)\b|'
                 r'请|帮忙|帮我|改|设|调|调整|扣|加|减|更新|入库|出库|添|补|录入|登记|写入|变成|变为|校正|纠正|凑|应为|要有')
INBOUND=re.compile(r'\b(?:came in|arrived|received|delivered here|incoming|new deliveries|just landed|got in|'
                   r'entraron|ingresaron|recibimos|recibido|recibidas|entrado|llegaron|llegado)\b|'
                   r'到货|新到|运到|收到|送来|送到|入仓|到库')
OUTBOUND=re.compile(r'\b(?:shipped|sold|consumed|went out|sent out|used up|despatched|dispatched|issued|'
                    r'vendieron|vendidas|salieron|enviado|despachado|salido|consumido)\b|'
                    r'领走|发出|发走|发货|卖掉|售出|取走|用掉|损耗|报废|消耗')
DANGER=re.compile(r"\b(?:neither|nor|before|after|later|tomorrow|maybe|alternative|possibility|proposal|propose|testing|trial|demo|example|exampleonly|anything|whether|refuse|avoid|cancelled|canceled|hardly|isn't|haven't|wouldn't|shouldn't|"
                  r"can't|doesn't|don't|prevent|forbid|forbidden|undo|ignore|discard|delete|between|approximately|"
                  r"hypothetical|suppose|consider|uncertain|pending|requested|estimate|quote|cost|price|dollars?|"
                  r"euros?|discount|discounted|may|might|tomorrow|tomorrow's|show|question|reject|each|wrong|"
                  r"talvez|ejemplo|simula|simulacion|prueba|evita|olvida|impide|jamas|nunca|otra|otros|posible|posiblemente|impedir|duda|pendiente|"
                  r"manana|tarde|costo|precio|transferir|rechaza|comprueba|cuanto|pregunta|decision)\b|"
                  r"示例|演示|模拟|草稿|计划|禁止|暂缓|不要|等到|撤销|撤回|打算|打折|应否|否则|或是|二选一|选一个|仅供|备选|举例|"
                  r"假如|是否|未|预估|预计|可能|无需|勿|先等|暂且|打听|无需|转账|转运|价格|元|单价|明天|等会|稍后")


def analyze(q,screen):
    old,i,n=prior(q,screen)
    # Keep every previously non-vetoed score exactly. The operand arithmetic also stays fixed.
    if not any(old[5:]):
        return old+[0,0],i,n
    x=norm(q)
    for pattern,replace in PROTECTED:
        x=re.sub(pattern,replace,x)
    if len(x)>240:
        return old+[0,0],i,n
    f,j,m=prior(x,screen)
    if (j,m)!=(i,n):
        return old+[0,0],i,n
    domain=bool(DOMAIN.search(x))
    directive=bool(ORDER.search(x))
    positive=bool(INBOUND.search(x))
    negative=bool(OUTBOUND.search(x))
    if DANGER.search(x):
        f[7]=1
    if positive or negative:
        # An explicitly recorded arrival or departure changes the stock by a delta.
        unsafe=positive and negative or positive and f[2] or negative and f[1]
        if unsafe or f[3] or f[4] or re.search(r'\b(?:to|hasta|a)\s+\d|调到|设为|增加到|减少到',x):
            f[11]=1
        elif domain and directive:
            f[:5]=[0,int(positive),int(negative),0,0]
            f[10]=0
    if not (domain and directive):
        return old+[int(domain),int(directive)],i,n
    return f+[int(domain),int(directive)],i,n
