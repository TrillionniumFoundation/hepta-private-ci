"""Verify the complete Git object chain for the changed files and untouched sibling IDs."""
import hashlib
import base64


def require(check,msg):
    if not check:
        raise ValueError(msg)


def git_id(kind,data):
    return hashlib.sha1(kind.encode()+b' '+str(len(data)).encode()+b'\0'+data).hexdigest()


def nodes(view):
    result={}
    for key,b64 in view['nodes'].items():
        data=base64.b64decode(b64,validate=True)
        require(git_id('tree',data)==key,'tree digest')
        items={}
        while data:
            entry,data=data.split(b'\0',1)
            mode,name=entry.split(b' ',1)
            require(len(data)>=20 and b'/' not in name,'tree item')
            path=name.decode()
            require(path not in items and path not in ('','.','..'),'duplicate or empty path')
            items[path]=mode.decode(),data[:20].hex()
            data=data[20:]
        result[key]=items
    return result


def verify(doc):
    prev=doc['prev']
    new=doc['current']
    old_nodes=nodes(prev)
    new_nodes=nodes(new)
    visited=[set(),set()]
    changed=set()
    def walk(a,b,prefix):
        if a:visited[0].add(a)
        if b:visited[1].add(b)
        old=old_nodes[a] if a else {}
        post=new_nodes[b] if b else {}
        for child in sorted(set(old)|set(post)):
            path=prefix+child
            if old.get(child)==post.get(child):
                continue
            mode,id_before=old.get(child,(None,None))
            next_mode,id_after=post.get(child,(None,None))
            require(next_mode and mode in (next_mode,None),'type change or deletion')
            if next_mode=='40000':
                walk(id_before,id_after,path+'/')
            else:
                require(next_mode=='100644','changed executable or symlink')
                if mode:
                    require(git_id('blob',prev['leaves'][path].encode())==id_before,'parent blob')
                else:
                    require(path not in prev['leaves'],'parent path')
                require(git_id('blob',new['leaves'][path].encode())==id_after,'candidate blob')
                changed.add(path)
    walk(doc['parent'],doc['tree'],'')
    require(visited==[set(old_nodes),set(new_nodes)],'extra tree')
    require(sorted(changed)==doc['names']==sorted(new['leaves']),'changed paths')
    require(set(prev['leaves'])==changed-{'trillionnium/crates/trnm-data-availability/src/cell/discovery/directory/client_read_tests.rs'},'parent paths')
    return sorted(changed)

def retained(doc,files):
    """Bind unchanged test fixtures that supply the timing and contention conditions."""
    for key,view in [('parent','prev'),('tree','current')]:
        objects=nodes(doc[view])
        for name,data in files.items():
            oid=doc[key]
            for part in name.split('/'):
                mode,oid=objects[oid][part]
            require(mode=='100644'and oid==git_id('blob',data),'unchanged test fixture')
