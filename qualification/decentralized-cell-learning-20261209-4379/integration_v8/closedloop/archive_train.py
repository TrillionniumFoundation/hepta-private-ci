"""Read a sanitized action stream, never replay an archived tool or raw argument."""
from collections import Counter
from rank import observation
from retail_world import *

TRAJECTORIES={'g':('gpt-4o-retail','27f588d9157513c3ad11de3db9e824021152d580'),
              's':('sonnet-35-new-retail','f2296500688950bac6c54578752ef134961aee06')}
KINDS_BY_NAME={'get_user_details':'user','get_order_details':'order','get_product_details':'product'}


def archive(allowed):
    outputs={'g':[],'s':[]}
    coverage={}
    for teacher,(filename,oid) in TRAJECTORIES.items():
        stats=Counter()
        body=gitfile('historical_trajectories/'+filename+'.json',oid)
        for t in json.loads(body):
            uid=t['info']['task']['user_id']
            if profile(uid) not in allowed or not 0<=t['trial']<4:continue
            stats['episodes']+=1
            s=State('noncancelled')
            order={}
            product={}
            trajectory=t['traj']
            for i,m in enumerate(trajectory):
                if m['role']!='assistant':continue
                calls=m.get('tool_calls') or []
                if not calls:
                    if not m.get('content'):stats['empty_reply']+=1
                    elif s.orders is None:stats['reply_before_profile']+=1
                    else:
                        stats['proxy_finish']+=1
                        outputs[teacher].append(observation(s,Choice('finish','')))
                        s.last='finish'
                    continue
                check(len(calls)==1,'stored item count')
                f=calls[0]['function']
                name=f['name']
                if name not in KINDS_BY_NAME:
                    stats['excluded_think' if name=='think' else 'outside_class']+=1
                    continue
                kind=KINDS_BY_NAME[name]
                stats['observed_'+kind]+=1
                args=f.get('arguments')
                if isinstance(args,str):
                    try:args=json.loads(args)
                    except ValueError:
                        stats['invalid_arguments']+=1
                        continue
                if not isinstance(args,dict):
                    stats['invalid_arguments']+=1
                    continue
                token=args.get(kind+'_id')
                if kind=='user':value='current' if token==uid else None
                elif kind=='order':value=order.get(token)
                else:value=product.get(token)
                choice=Choice(kind,value)
                if not value or choice not in s.choices():
                    stats['unbound_'+kind]+=1
                    continue
                ret=trajectory[i+1]
                check(ret['role']=='tool' and ret['name']==name
                      and ret['tool_call_id']==calls[0]['id'],'observed return')
                # Commit the label before considering the content of the return.
                outputs[teacher].append(observation(s,choice))
                stats['usable_'+kind]+=1
                try:
                    d=json.loads(ret['content'])
                    if kind=='user':
                        keys=d['orders']
                        if s.orders is not None and set(keys)!=set(order):
                            stats['changed_profile']+=1
                            s.take(choice,None)
                            continue
                        record={'orders':[order.setdefault(k,'o'+str(len(order))) for k in keys]}
                    elif kind=='order':
                        if d['order_id']!=token or d['status'] not in STATUS:
                            stats['out_of_scope_result']+=1
                            s.take(choice,None)
                            continue
                        record=dict(order_id=value,status=d['status'],
                             items=[dict(product_id=product.setdefault(x['product_id'],'p'+str(len(product))))
                                    for x in d['items']])
                    else:
                        if d['product_id']!=token:
                            stats['out_of_scope_result']+=1
                            s.take(choice,None)
                            continue
                        record={'product_id':value}
                except (TypeError,ValueError,KeyError):
                    stats['invalid_result']+=1
                    record=None
                s.take(choice,record)
        coverage[teacher]=dict(stats)
    return outputs,coverage
