"""Build projections locally from public simulator history. Export only controlled English templates."""
from pathlib import Path
from collections import Counter
import hashlib,json,sys
root=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
canonical=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
SERVICE={'airline':'Air travel','retail':'Retail'}
ROLE={'start':'No preceding turn','user':'Customer message','tool':'Tool result','agent':'Assistant turn'}
RESULT={'':'none','error':'error indicator','empty':'empty','struct':'structured data','str':'plain text'}
PREVIOUS={
'start':'no prior action','reply':'conversation response','calculate':'arithmetic calculation',
'book_reservation':'booking creation','cancel_reservation':'booking cancellation',
'get_reservation_details':'booking detail lookup','get_user_details':'customer profile lookup',
'list_all_airports':'airport listing','search_direct_flight':'nonstop flight search',
'search_onestop_flight':'one stop flight search','send_certificate':'certificate issue',
'transfer_to_human_agents':'human support handoff',
'update_reservation_baggages':'baggage change','update_reservation_flights':'flight change',
'update_reservation_passengers':'passenger change','cancel_pending_order':'pending order cancellation',
'exchange_delivered_order_items':'delivered item exchange','find_user_id_by_email':'profile lookup by email',
'find_user_id_by_name_zip':'profile lookup by name and postal area','get_order_details':'order detail lookup',
'get_product_details':'product detail lookup','list_all_product_types':'product type listing',
'modify_pending_order_address':'pending order destination change','modify_pending_order_items':'pending order item change',
'modify_pending_order_payment':'pending order payment change','modify_user_address':'profile destination change',
'return_delivered_order_items':'delivered item return'}
RUN=['zero','one','at least two']
LENGTH=['zero','one','two','three','four','at least five']
def body(p):
    dm,b,v,l,n,c=p
    assert type(n) is type(c) is int and 0<=n<=2 and 0<=c<=5
    return dict(state=f'{SERVICE[dm]} support. {ROLE[b]}. Previous action was {PREVIOUS[v]}. Result type was {RESULT[l]}. Consecutive tool actions numbered {RUN[n]}. Prior assistant actions numbered {LENGTH[c]}.')
def project():
    sys.path.insert(0,str(root.parent/'teacher'))
    from smallio import streaming_raw
    from traces import parse
    out=set()
    for dm,_,_,row in streaming_raw():
        for prefix,_ in parse(row,dm,Counter()):
            b,v,l,s,_,n=prefix
            item=(dm,b,v,l,min(n,2),min(len(s),5))
            body(item)
            out.add(item)
    assert len(out)==168
    return sorted(out)
def render(ordered):
    panel=[]
    for i,p in enumerate(ordered):
        state=body(p)
        assert state['state'].isascii() and set(state['state'])<=set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ .')
        panel.append(dict(id=i,projection=p,body=state,key=sha(canonical(state))))
    assert len(panel)==len(set(x['key'] for x in panel))==168
    return panel
def run():
    panel=render(project())
    blob=json.dumps(panel,ensure_ascii=False,indent=2).encode()
    dst=root/'PANEL.json'
    if dst.exists():assert dst.read_bytes()==blob
    else:
        with dst.open('xb') as f:f.write(blob)
    print(len(panel),sha(blob))
if __name__=='__main__':run()
