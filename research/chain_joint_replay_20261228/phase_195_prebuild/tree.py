import hashlib

def need(cond,label):
    if not cond:
        raise ValueError(label)


def oid(kind,data):
    return hashlib.sha1(kind.encode()+b' '+str(len(data)).encode()+b'\0'+data).hexdigest()


def tree(idx):
    root={}
    for p,(mode,h,count) in idx.items():
        *prefix,name=p.encode().split(b'/')
        d=root
        for part in prefix:
            d=d.setdefault(part,{})
        need(name and name not in d and mode in ('100644','100755','120000','40000') and count>0,'tree entry')
        d[name]=mode,h

    def walk(d):
        blocks=[]
        for key,item in d.items():
            mode,h=('40000',walk(item)) if isinstance(item,dict) else item
            blocks.append((key+(b'/'if mode=='40000'else b''),mode.encode()+b' '+key+b'\0'+bytes.fromhex(h)))
        return oid('tree',b''.join(data for _,data in sorted(blocks)))

    return walk(root)


