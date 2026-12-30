"""Independent read-only JD AX result semantics, not an input authority.

Only explicit accessible result/card/title/price structure is accepted. No
resource ID is claimed to have been observed on the device by this revision.
Unknown native layouts return partial instead of guessing product attribution.
"""
from decimal import Decimal
from hcsn_receipt_common import *

PACKAGE='com.jingdong.app.mall'
VERSION=103168
APK='1fbdbbe1de6201856913ed40eacaa032075638a0a52f7f9d586cba23b41a8a6d'
SIGNER='a5fdbfa8a769a9f2041c7f6706a52b8d981c0f12a6f10e989a9f583a43ed217d'
SEARCH_LABELS=('搜索','搜索商品','搜索关键词','搜索词','商品搜索','搜索京东商品')

def nodes(ax):
    rows=ax.get('nodes');need(type(rows) is list and 0<len(rows)<=4096,'JD_COMPLETE_AX_BOUND')
    byid={};paths={};children={}
    for n in rows:
        need(type(n) is dict and match(r'n[0-9]+',n.get('id')) and match(r'0(?:/[0-9]+)*',n.get('path'))
          and n['id'] not in byid and n['path'] not in paths and n.get('window')==ax['window_id'],'JD_AX_IDENTITIES')
        for key in ('text','description','hint','resource','class','parent'):
            need(type(n.get(key)) is str and len(n[key])<=8192,'JD_AX_STRING_'+key)
        for key in ('visible','enabled','password','editable','clickable','scrollable','showing_hint_text'):
            need(type(n.get(key)) is bool,'JD_AX_BOOLEAN_'+key)
        need(type(n.get('actions')) is list and len(n['actions'])<=64 and all(integer(a) for a in n['actions']),'JD_AX_ACTIONS')
        box=n.get('bounds');need(type(box) is list and len(box)==4 and all(integer(b) for b in box),'JD_AX_BOUNDS')
        need(integer(n.get('children')) and 0<=n['children']<=4096,'JD_AX_CHILDREN')
        byid[n['id']]=n;paths[n['path']]=n;children[n['id']]=[]
    need('0' in paths and paths['0']['parent']=='','JD_AX_ROOT')
    for n in rows:
        if n['path']=='0':continue
        p=byid.get(n['parent']);need(p is not None and p['path']==n['path'].rsplit('/',1)[0],'JD_AX_PARENT')
        children[p['id']].append(n)
    for n in rows:
        need(len(children[n['id']])==n['children'] and
          all(n['path']+'/'+str(i) in paths for i in range(n['children'])),'JD_AX_COMPLETE_ORDERED_CHILDREN')
    return byid,children

def usable(n):return n['visible'] and n['enabled'] and not n['password']
def inside(outer,inner):return outer[0]<=inner[0]<inner[2]<=outer[2] and outer[1]<=inner[1]<inner[3]<=outer[3]
def descendant(n,p):return n['id']==p['id'] or n['path'].startswith(p['path']+'/')
def query_node(n):
    return usable(n) and n['editable'] and 2097152 in n['actions'] and (n['hint'] in SEARCH_LABELS
      or n['description'] in SEARCH_LABELS or re.search(r'(?:search|query)',n['resource'],re.I) is not None)

def _partial(ax,query,reason):
    return {'schema':'hepta.hcsn-jd-visible-products.v1','verified':False,'status':'partial',
      'query':query,'observation_id':ax.get('observation_id'),'graph_sha256':ax.get('graph_sha256'),
      'reason':reason,'products':[],'grants_action_authority':False,'checkout_or_stock_verified':False,
      'all_result_pages_exhausted':False,'evidence_scope':'AX semantics only; original receipt chain required separately',
      'device_layout_qualification_claimed':False}

def _title(n):
    if n['description']!='商品名称' or not n['text'] or n['editable']:return None
    raw=n['text']
    if len(raw.encode('utf-16-le','strict'))>512 or raw!=raw.strip() or any(c in raw for c in '\r\n\t'):return None
    if re.fullmatch(r'[¥￥0-9.,\s]+',raw) or any(w in raw for w in ('猜你喜欢','搜索历史','热门搜索','正在加载')):return None
    return raw

def _price(n):
    if n['description'] not in ('价格','商品价格','售价') or n['editable']:return None
    raw=n['text'];m=re.fullmatch(r'[¥￥]((?:[0-9]+|[1-9][0-9]{0,2}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?)',raw)
    if m is None:return None
    amount=Decimal(m[1].replace(',',''))
    if not Decimal('0')<amount<=Decimal('10000000'):return None
    return {'literal':raw,'currency':'CNY','amount':format(amount,'f'),
      'scope':'exact displayed card price; availability, tax and checkout total not verified'}

def verify_visible_products(ax,query):
    """Verify explicit result-card semantics without altering original flags."""
    need(type(query) is str and 1<=len(query.encode('utf-16-le','strict'))//2<=32
      and query==query.strip() and not any(c in query for c in '\r\n\t'),'JD_EXACT_QUERY_LITERAL')
    fields(ax,{'schema':'hepta.general-app-observation.v1','package':PACKAGE,'complete':True,
      'physical_input_count':0},'JD_RESULT_REAL_PACKAGE_DOMAIN')
    need(integer(ax.get('display_id')) and ax['display_id']>1 and exact_id(ax.get('observation_id'))
      and digest(ax.get('graph_sha256')),'JD_RESULT_OBSERVATION_IDENTITY')
    byid,children=nodes(ax);rows=list(byid.values())
    containers=[n for n in rows if usable(n) and not n['editable'] and n.get('collection') is True
      and n['description'] in ('搜索结果','搜索结果：'+query)]
    if len(containers)!=1:return _partial(ax,query,'unique_explicit_search_result_collection_not_observed')
    container=containers[0]
    fields_on_page=[n for n in rows if usable(n) and n['text']==query and not n['showing_hint_text']
      and (query_node(n) or n['description'] in ('搜索关键词','搜索词')) and not descendant(n,container)]
    if container['description']!='搜索结果：'+query and len(fields_on_page)!=1:
        return _partial(ax,query,'exact_current_query_not_bound_to_result_collection')
    if any(usable(n) and not descendant(n,container) and (n['text'] in ('搜索历史','历史搜索','猜你喜欢','为你推荐')
      or n['description'] in ('搜索历史','历史搜索','猜你喜欢','为你推荐')) for n in rows):
        return _partial(ax,query,'history_or_recommendation_surface_is_ambiguous')
    cards=[n for n in children[container['id']] if usable(n)]
    if not 1<=len(cards)<=64:return _partial(ax,query,'visible_result_card_count_not_supported')
    products=[];excluded=[]
    for card in cards:
        if not inside(container['bounds'],card['bounds']):return _partial(ax,query,'result_card_outside_actual_collection')
        descendants=[n for n in rows if descendant(n,card) and usable(n)]
        if any(n['text'] in ('广告','赞助','推广') or n['description'] in ('广告','赞助','推广') for n in descendants):
            excluded.append({'node_id':card['id'],'reason':'explicit_advertisement'});continue
        titles=[(n,_title(n)) for n in descendants if _title(n) is not None]
        prices=[(n,_price(n)) for n in descendants if _price(n) is not None]
        if len(titles)!=1 or len(prices)!=1:return _partial(ax,query,'unique_explicit_title_and_displayed_price_not_observed_in_same_card')
        title,raw_title=titles[0];price,raw_price=prices[0]
        if title['id']==price['id'] or not inside(card['bounds'],title['bounds']) or not inside(card['bounds'],price['bounds']):
            return _partial(ax,query,'title_or_price_not_attributed_to_actual_card')
        if any(w in (n['text']+' '+n['description']) for n in descendants for w in ('定金','券后','分期','每月','起价','价格区间')):
            return _partial(ax,query,'conditional_or_nonfinal_displayed_price_is_ambiguous')
        products.append({'card_node_id':card['id'],'card_path':card['path'],
          'title_node_id':title['id'],'title_path':title['path'],'title_literal':raw_title,
          'price_node_id':price['id'],'price_path':price['path'],'displayed_price':raw_price})
    if not products:return _partial(ax,query,'no_nonadvertisement_product_with_attributed_price')
    result=_partial(ax,query,None)
    result.update(verified=True,status='verified_visible_cards',products=products[:3],
      visible_product_count=len(products),returned_card_count=min(3,len(products)),
      output_bounded_to_three_cards=len(products)>3,result_container_node_id=container['id'],
      result_container_path=container['path'],excluded_cards=excluded,
      query_node_id=fields_on_page[0]['id'] if len(fields_on_page)==1 else None,
      contract='explicit accessible search-results collection and per-card title/price labels')
    return result
