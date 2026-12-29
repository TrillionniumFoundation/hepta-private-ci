"""Check local manifests only. Reading Git contents again requires inventory.py."""
from inventory import *


def verify():
    tree=json.loads((HERE/'tree.json').read_bytes())
    check(tree['commit']=='f8348ee430fcb6ec201c673b10bda82125c4d060' and tree['count']==23725,'snap')
    objects=json.loads((HERE/'objects.json').read_bytes())
    stats=json.loads((HERE/'numbers.json').read_bytes())
    check(stats==describe(objects),'object summary')
    rows=(HERE/'paths.tsv').read_text().splitlines()
    p={};bad=[];partial=[];groups={}
    for line in rows:
        h,n,path=line.split('\t')
        check(path not in p and 'hcsn' in path.lower() and objects[h][0]==int(n),'identity')
        p[path]=h
        check(len(objects[h][1])==64,'fingerprint')
        if objects[h][2]=='invalid_archive':bad.append(path)
        if objects[h][2]=='json_other':partial.append(path)
    check(len(p)==2530 and len(set(p.values()))==len(objects)==2230,'paths')
    check(len(bad)==7 and all(re.search('/(bad_patch_candidate|bad_source_patch|corrupt_snapshot)/',v) for v in bad),'negative fixtures')
    check(len(partial)==4 and sum('occupied/ADOPTED.json' in x for x in partial)==3
          and 'tools/hcsn/native_financial_r20_20261101/development01/SUMMARY.json' in partial,'parse anomalies')
    remote=json.loads((HERE/'archive.json').read_bytes())
    check(objects[GIANT]==[remote['size'],remote['sha256'],'archive',remote['entries'],remote['size_unpacked'],[]]
          and remote['integrity'] and remote['git']==GIANT,'largest')
    reconstructed=json.loads((HERE/'joins.json').read_bytes())
    check(sum(x['parts'] for x in reconstructed.values())==stats['types']['part']==15,'fragments')
    return dict(paths=len(p),objects=stats['files'],bytes=stats['bytes'],other_json=partial,
                negative_zip_paths=len(bad),remote_crc=remote['integrity'],reloaded=False)


if __name__=='__main__':
    for row in (HERE/'RESULTS.sha256').read_text().splitlines():
        h,n=row.split()
        check(hashlib.sha256((HERE/n).read_bytes()).hexdigest()==h,n)
    print(json.dumps(verify(),indent=2))
