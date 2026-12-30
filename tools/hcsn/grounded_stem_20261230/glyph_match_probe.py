"""Synthetic contrasts. Labels describe the change, never the raster result."""
from glyph_match_export import issue,payload,render,layout_for
from glyph_match import compare
import json
import sys


def row(k,name,hotel=False):
    if hotel:
        return dict(tx=f'D{k:03d}',domain='hotel',venue=name,date='05-16',time=None,
                    people=3,rooms=2,nights=4)
    return dict(tx=f'D{k:03d}',domain='restaurant',venue=name,date='05-16',time='19:42',
                people=3,rooms=None,nights=None)


def probes():
    groups={}
    groups['ordinary']=[
        ('english_same','Cedar Loom','Cedar Loom'),
        ('chinese_same','晨杉小屋','晨杉小屋'),
        ('english_insert','Silver Owl','Silver Owls'),
        ('english_delete','Pebble Grains','Pebble Grain'),
        ('english_case','West Wings','West wings'),
        ('chinese_insert','紫云湾','紫云海湾'),
        ('chinese_delete','七松渡口','七松渡'),
        ('chinese_substitute','竹林巷','竹园巷'),
        ('double_space','Meadow Nut','Meadow  Nut'),
        ('two_services','Lantern Gem','Lantern Gem')]
    groups['lookalike']=[
        ('composed','Caf\u00e9 Orion','Cafe\u0301 Orion'),
        ('angstrom','\u00c5 Raven','\u212b Raven'),
        ('cyrillic_upper','Astra Vale','\u0410stra Vale'),
        ('cyrillic_lower','Pond Nest','P\u043end Nest'),
        ('compat_ideograph','神鸟居','\ufa19鸟居'),
        ('rare_ideographs','岚\U00030000屋','岚\U00030001屋'),
        ('hidden_suffix','Juniper'+'w'*78+'1','Juniper'+'w'*78+'2'),
        ('ligature','Finch field','Finch \ufb01eld'),
        ('hyphens','Fox\u2010Firth','Fox\u2011Firth'),
        ('variation','烛光阁','烛光阁\ufe0f')]
    groups['other']=[
        ('space_nonbreaking','Cloud Pearl','Cloud\u00a0Pearl'),
        ('space_invisible','Cloud Pearl','Cl\u200boud Pearl'),
        ('space_trailing','Cobalt Wave','Cobalt Wave '),
        ('fullwidth','A客舍','Ａ客舍'),
        ('wrong_domain','Early Plum','Early Plum'),
        ('time','Quartz Vale','Quartz Vale'),
        ('date','Shore Lilac','Shore Lilac'),
        ('guests','暮雨山居','暮雨山居'),
        ('rooms','星野客房','星野客房'),
        ('nights','雪灵花园','雪灵花园')]
    for group,checks in groups.items():
        left=[]
        right=[]
        for i,(key,x,y) in enumerate(checks):
            hotel=key in ('rooms','nights') or (key not in ('time','two_services') and i%2==1)
            a=row(i,x,hotel)
            b=row(i,y,hotel)
            if key=='two_services':
                b=row(i,y,True)
            if key=='wrong_domain':
                b['domain']='r\u0435staurant'   # Cyrillic small ie
            if key=='time':
                b['time']='19:47'
            if key=='date':
                b['date']='05-18'
            if key=='guests':
                b['people']=5
            if key=='rooms':
                b['rooms']=1
            if key=='nights':
                b['nights']=3
            left.append(a)
            right.append(b)
        yield group,[x[0] for x in checks],left,right


def valid(x):
    return issue({k:v for k,v in x.items() if k!='tx'}) is None


def measure(a,b):
    with render(payload(a,False)) as left,render(payload(b,False)) as right:
        data=compare(left,right,layout_for(1+len(a)))
    return data


def cases():
    out=[]
    for group,names,a,b in probes():
        data=measure(a,b)
        items=[]
        for i,name in enumerate(names):
            changes=sorted(k for k in a[i] if a[i][k]!=b[i][k])
            counts=[r['body'][i] for r in data['counts']]
            item=dict(test=name,admissible=valid(a[i]) and valid(b[i]),changes=changes,
                      identical_pixels=not any(map(sum,counts)),diff=counts)
            print(group,name,item['admissible'],changes,[sum(v) for v in counts],file=sys.stderr,flush=True)
            items.append(item)
        out.append(dict(group=group,items=items,page=data))
    return out


if __name__=='__main__':
    print(json.dumps(cases(),sort_keys=True,separators=(',',':')))
