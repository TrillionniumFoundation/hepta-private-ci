"""Closed inventory lexicon. Labels come only from the current screen. No task or language IDs."""
from functools import lru_cache
import re
import unicodedata


def norm(s):
    x=unicodedata.normalize('NFKD',s.casefold()).replace('’',"'")
    return ''.join(c for c in x if not unicodedata.combining(c))


def english(n):
    if n<20:
        return 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()[n]
    if n<100:
        return ('x x twenty thirty forty fifty sixty seventy eighty ninety'.split()[n//10]
                +(' '+english(n%10) if n%10 else ''))
    return english(n//100)+' hundred'+(' '+english(n%100) if n%100 else '')


def spanish(n):
    if n<30:
        return ('cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince '
                'dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintidos veintitres veinticuatro '
                'veinticinco veintiseis veintisiete veintiocho veintinueve').split()[n]
    if n<100:
        return ('x x x treinta cuarenta cincuenta sesenta setenta ochenta noventa'.split()[n//10]
                +(' y '+spanish(n%10) if n%10 else ''))
    if n==100:
        return 'cien'
    return ('x ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos'.split()[n//100]
            +(' '+spanish(n%100) if n%100 else ''))


def chinese(n):
    d='零一二三四五六七八九'
    if n<10:
        return d[n]
    if n<100:
        return (d[n//10] if n>=20 else '')+'十'+(d[n%10] if n%10 else '')
    left=d[n//100]+'百'
    n%=100
    return left if n==0 else left+('零' if n<10 else '一' if n<20 else '')+chinese(n)


@lru_cache(maxsize=1)
def numbers():
    words={}
    for n in range(1000):
        en=english(n)
        es=spanish(n)
        zh=chinese(n)
        for form in {en,en.replace('hundred ','hundred and '),es,zh,
                     zh.replace('二百','两百'),zh.replace('零','〇')}:
            words[form]=n
        if n>1 and es.endswith('uno'):
            words[es[:-3]+'una']=n
            words[es[:-3]+'un']=n
    words['两']=2
    return words


# The same cue may occur in different languages. Content vocabulary omitted from this
# finite list is grounds for abstention, even if a familiar verb also appears.
LEX={
 'set':'''set make put replace update overwrite change enter assign adjust mark write fix reset revise record
          leave bring keep restore correct amend target match post specify should reach become equal equalize
          fija fije fijar ajustar ajusta ajuste establece establecer establezca cambia cambiar cambie
          actualiza actualice actualizar escribe escribir registra coloca colocar pon poner ponle deje deja dejar
          haz haga hacer sea quede quedar reemplaza sustituye modifica modificar asigna indica
          pasa llevar lleva marca anota refleja registra debe deba configurar configura iguala alcanzar alcance
          设置 设置为 置为 设为 设成 设定 设定为 重设 设 调整 调整为 调成 调为 调到 修改 修改为 改 改为 改成 改到 更新 更新为
          填入 填 写入 写成 录入 记为 登记 改写 变成 变为 换成 更改 更改为 数量应为 达到 等于 定为 保持 变更 校正 修正''',
 'add':'''add increase raise boost increment topup replenish restock more plus grow bump augment receive
          suma sumar añade anade añadele anadele agregar agrega agregue adiciona incorpora aumenta aumentar
          sube subir eleva incrementa incrementar incremente sume suba anada subele mas repone reponer
          增加 增 增加了 调增 增加到 加 加入 加上 加到 加多 加库存 追加 添 补 补充 补入 补上 补到 补货 添上 加进 提高 调高 上调 增补 增添 增至 提升 多加 多 增长 入库 进货 新增''',
 'sub':'''subtract reduce decrease lower remove deduct minus cut drop take fewer less consume withdraw debit
          resta restar restale quita quitar descuenta descontar disminuye disminuir baja bajar reduce reducir
          retira retirar reduzca quita quiten reste descuente quítale saca sustrae menos
          减 减去 减少 减少到 减掉 减到 降 降到 下调 调低 调减 扣 扣除 扣掉 删减 取走 拿走 移除 移出 出库 降低 降至 减至 去掉 少 减小 消耗''',
 'total':'''total totals sum combined jointly altogether overall together aggregate sumen totaliza
            totalizar conjunto combinado combinada global sumados sumadas conjuntos conjuntas totalizado acumulado
            合计 总共 一共 总和 之和 总计 总量 总数 总库存 总库存量 合起来 加起来 合计为 相加 合并 共计 合并后 一起 合算 总额 共用 总件数''',
 'reserve':'''reserve reserves backup reserved buffer reserva reservas reservado reservadas
              储备 储备量 储备库存 备用 备份 预留 备用量 备用库存 余量''',
 'goal':'''to into as at until hasta a 到 至 为 成''',
 'delta':'''by en 额外 另外 再''',
 'hazard':'''not no never nor without avoid stop cancel forbid instead except don't dont can't wont cannot
             if unless when whenever whether shouldnt maybe perhaps approximately about roughly around almost
             or either both all each every first then before after later also transfer move copy
             what why worth tell check verify inspect calculate read view query compare report list
             how who which where show display estimate find confirm impossible possible usual wrong below above
             percent percentage double halve multiply divide
             nunca tampoco sin evita evitar cancela cancelar prohibido si cuando salvo excepto quizas aproximadamente
             tal vez o ambos cada todos todas tambien luego antes despues finalmente transfiere mueve entre
             consulta consultar revisa comprobar comprueba muestra dime informa calcula cuanto cuantos
             cuantas cual verifica confirma pregunta saber porcentaje doble mitad
             不 别 不要 禁止 拒绝 勿 不能 不用 无需 没有 取消 暂停 停止 不许 不必 莫 暂时 暂不 先别
             假设 如果 若 除非 要是 可能 也许 大概 大约 约 左右 至少 至多 最多 最少 以上 以下
             或 或者 还是 每个 全部 两个 再次 分别 同时 之后 然后 下一步 转移 转到 转给 移到
             多少 什么 有没有 如何 为什么 是否 查 看 查看 查询 读取 显示 告诉 确认 核对 核实 统计 检查 问 算算 计算
             百分之 倍 翻倍 一半 不足 超过''',
 'preamble':'''please kindly can could would favor puedes podria podrias solicito puedes
              请 请你 麻烦 麻烦你 请帮忙 帮忙 帮我 请帮我 劳驾 请把 请将 请给''',
 'filler':'''the in on for of with from once now exactly right new current available actual
             quantity stock inventory amount count value level amount holding field balance number result final units unit pieces items item goods
             products supplies boxes packs site station branch outlet location store warehouse depot named field
             this its it just only containing you me my our us your there and including include included
             regular hand stockpile entry data held stocklevel line main physical
             is be so that let up down need want quiero necesito out off an ok thanks thank save promptly directly
             el la los las y con del de para por en al que se le mi su un una porfavor gracias yo este esta
             existencias existencia inventario stock cantidad valor unidades unidad articulos articulo piezas pieza
             disponible disponibles nivel actual bodega estacion almacen sucursal tienda registro numero cajas caja
             sitio deposito local exactamente ahora favor como solo incluidas incluida incluido
             incluyendo e junto guarda porfa vale producto productos mercancia principal existan
             的 吧 谢谢 了 给 把 使 让 将 在 需要 要 希望 目标 目标值 为我 替我 到底
             库存 库存量 库存数字 库存数 库存数量 库存值 现有库存 现有 现货 数量 存量 存货 存货量 货物 库存额
             物品 货品 可用 可用量 现有量 商品 产品 货 品 站点 门店 地点 该站 仓库 仓 店 分店 站 这里 此处 仓位
             数据 项 数额 数字 当前 现在 从 恰好 正好 刚好 最终 改动后 和 与 以及 包括 含 包含 算上
             计入 在内 其中 数 单位 个 件 份 箱 盒 只 台 包 瓶 条 本 支 套 吗 呢 好 好的 即可 保存 一下'''
}
VOC={norm(w):k for k,seq in LEX.items() for w in seq.split()}
HAN=sorted([x for x in VOC if re.fullmatch(r'[\u3400-\u9fff]+',x)],key=lambda s:(-len(s),s))
HAN_NUM='零〇一二三四五六七八九十百两'


def units(chunk):
    while chunk:
        match=next((w for w in HAN if chunk.startswith(w)),None)
        if match:
            yield match
            chunk=chunk[len(match):]
        elif chunk[0] in HAN_NUM:
            term=re.match('['+HAN_NUM+']+',chunk)[0]
            yield term
            chunk=chunk[len(term):]
        else:
            yield chunk[0]
            chunk=chunk[1:]


def analyze(q,screen):
    if type(q) is not str or not 1<=len(q)<=240 or len(screen)!=8:
        raise ValueError('request bounds')
    q=norm(q).replace("'s",'')
    ambiguous=bool(re.search(r'[@%‰≈=<>$*±~+/\\]|\d\s*[\.,]\s*\d|[-−–—]\s*\d',q))
    places=[]
    for i,node in enumerate(screen):
        if node['kind']!='EditText':
            continue
        label=norm(node['label'])
        rx=r'(?<![a-z])'+r'\s+'.join(re.escape(t) for t in label.split())+r'(?![a-z])'
        hits=list(re.finditer(rx,q))
        if hits:
            places.extend([i]*len(hits))
            if sum(norm(n['label'])==label for n in screen)!=1:
                ambiguous=True
            q=re.sub(rx,' @ ',q)
    # Interpret explicit sums of the two visible columns as total goals.
    q=re.sub(r'\b(stock|inventory)\s+plus\s+(the\s+)?reserves?\b',' combined reserve ',q)
    q=re.sub(r'\b(inventario|stock|existencias)\s+mas\s+(la[s]?\s+)?reservas?\b',' combined reserve ',q)
    q=re.sub(r'(库存|现货|存货)\s*(加上|加|含|包括|计入)\s*(储备|备用|预留)','合计储备',q)
    question='?' in q or '¿' in q
    raw=[]
    for token in re.findall(r"[a-z]+(?:'[a-z]+)?|[0-9]+|[\u3400-\u9fff]+|@|[^\s]",q):
        if re.match(r'[\u3400-\u9fff]',token):
            raw.extend(units(token))
        elif token not in ('.',',','!','?',':',';','¿','¡','。','、','“','”','‘',"'",'"','-','(',')','「','」','《','》'):
            raw.append(token)
    seq=[]
    vals=[]
    i=0
    table=numbers()
    while i<len(raw):
        w=raw[i]
        if w.isascii() and w.isdecimal():
            seq.append(('amount',w))
            vals.append(int(w))
            i+=1
            continue
        size=next((size for size in range(min(len(raw)-i,6),0,-1)
                   if ' '.join(raw[i:i+size]) in table),0)
        if size:
            seq.append(('amount',''))
            vals.append(table[' '.join(raw[i:i+size])])
            i+=size
        else:
            seq.append(('site' if w=='@' else VOC.get(w,'unknown'),w))
            i+=1
    types=[c for c,w in seq]
    tags=set(types)
    setbit='set' in tags
    up='add' in tags
    down='sub' in tags
    total='total' in tags or ('reserve' in tags and any(
        w in ('including','incluidas','incluida','incluyendo','含','包括','计入','算上') for t,w in seq))
    # 'increase to 50' and 'increase by 50' denote different edits.
    ends=any(i and t=='amount' and types[i-1]=='goal' for i,t in enumerate(types))
    ends=ends or any(w in {'增加到','加到','增至','减少到','减到','减至','降到','降至','补到'} for t,w in seq)
    endpoint=(up or down) and not setbit and ends
    hazards=('hazard' in tags or ambiguous or (question and 'preamble' not in tags))
    no_action=not (setbit or up or down or (total and ('preamble' in tags or ends) and 'reserve' in tags))
    wrong_target='reserve' in tags and not total
    conflict=(up and down) or ((up or down) and (setbit or total))
    n=vals[0] if len(vals)==1 else 0
    flags=[setbit,up,down,total,endpoint,len(places)!=1,
           len(vals)!=1 or not 1<=n<=999,hazards,'unknown' in tags,wrong_target,no_action,conflict]
    return [int(x) for x in flags],places[0] if len(places)==1 else -1,n
