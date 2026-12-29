from inventory import *
def joined(folder):
    sets={}
    for line in (HERE/'paths.tsv').read_text().splitlines():
        h,n,p=line.split('\t')
        if not re.search(r'\.part[0-9]*$',p):continue
        key=p.split('.golden.')[0]+'.golden' if '.golden.' in p else p.rsplit('/',1)[0]
        sets.setdefault(key,[]).append((p,h))
    groups={}
    for key,seq in sets.items():
        merged=b''.join((folder/h).read_bytes() for p,h in sorted(seq))
        kind,c,u,_=classify(key,merged)
        groups[key]=dict(parts=len(seq),sha256=hashlib.sha256(merged).hexdigest(),bytes=len(merged),kind=kind,count=c,units=u)
    return groups
if __name__=='__main__':print(json.dumps(joined(Path(sys.argv[1])),indent=2))
