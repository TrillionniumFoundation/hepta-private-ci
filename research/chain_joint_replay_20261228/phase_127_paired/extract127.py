"""Optional source-to-anonymous projection. Reads archived statistics only."""
import argparse
import base64
import csv
from hashlib import sha1, sha256
import io
import json
import lzma
from pathlib import Path
import sys
import zlib

HERE = Path(__file__).resolve().parent
HEPTA = Path('research/chain_joint_replay_20261228')
LOCAL = "2df6495ed308ca5315506e2f3c20c0b5bd6c6e930584054d71fb7837a78a0a90"
PRIVATE = "d1906f0a279b9904239e7506ddfb7a8e55e5b3255d86b641004b5bc79dd60b3c"
DIGEST = lambda b: sha256(b).hexdigest()


def need(value, what):
    if not value:
        raise ValueError(what)


def pins(path, expected):
    b = (HERE / path).read_bytes()
    need(DIGEST(b) == expected, path)
    return json.loads(b)


def unpack(payload, digest, n):
    need(len(payload) == (n + 3) // 4, 'length')
    bits = bytes((payload[i // 4] >> (i % 4 * 2)) & 3 for i in range(n))
    need(max(bits) < 3 and DIGEST(bits) == digest, 'packed predictions')
    return bits


def old(data):
    p = 'stage2/lexical/'
    summary = json.loads(data[p+'summary.json'])
    index = json.loads(data[p+'index_report.json'])
    freeze = json.loads(data[p+'freeze.json'])
    need(summary['all_five_evaluation_windows_previously_seen'] and
         not summary['production_authority'] and not summary['unseen_future_window'], 'historical')
    def table(key, digest):
        b = lzma.decompress(data[p+key+'.tsv.xz'])
        need(DIGEST(b) == digest, key)
        return list(csv.DictReader(io.StringIO(b.decode()), delimiter='\t'))
    rows = table('paired_rows', summary['sample_table']['uncompressed_sha256'])
    files = table('paired_files', summary['file_table']['uncompressed_sha256'])
    ix = table('index', summary['index'])
    need(len(ix) == len(rows) == 2461 and len(files) == 309 and
         data[p+'paired_rows.tsv.xz'] == data['stage4/xfer/prior.tsv.xz'], 'old tables')
    for key in ('controls','lexical','route'):
        base = ('stage2/cloud/' if key == 'route' else p) + key
        r = json.loads(data[base+'.json.receipt.json'])
        b = data[base+'.json']
        need(r['state']=='COLLECTED' and r['provider']=='colab' and r['outcome']['compute_succeeded']
             and r['file']=={'size':len(b),'sha256':DIGEST(b)}, 'receipt '+key)
        s = DIGEST(data[base+'_colab.py']) if key!='route' else '5daca194def889eb40eb052842fc859561d582543ecf504da79ef9d37aea80f5'
        need(r['source_sha256']==s, 'source '+key)
    route = json.loads(data['stage2/cloud/route.json'])
    c, l = [json.loads(data[p+k+'.json']) for k in ['controls','lexical']]
    need(all(not d['heldout_labels_supplied'] and d['n']==2461 for d in (c,l)), 'prediction metadata')
    arms = c['controls']+['lexical']
    a = unpack(zlib.decompress(base64.b64decode(c['predictions_u2le_zlib'])), c['predictions_sha256'], 7*len(rows))
    b = unpack(base64.b64decode(l['predictions_u2le']), l['pred_sha256'], len(rows))
    groups, paths, seen, out = {}, {}, {}, []
    n = [0]*7
    for i, (r, s) in enumerate(zip(rows, ix)):
        need(all(r[k] == s[k] for k in ['part','file','label','row']) and int(r['row']) == i, 'old id')
        part, f = int(r['part']), int(r['file'])
        need(paths.setdefault(f,s['path_sha256']) == s['path_sha256'], 'old file identity')
        n[part] += 1
        z = [*a[i*7:i*7+7], b[i]]
        need(z == [int(r[k]) for k in arms], 'prediction order')
        hits = ''.join(str(int(x==int(r['label']))) for x in z)
        groups.setdefault((part,f),[]).append(hits)
        if part == 4:
            out.append([seen.setdefault(f,len(seen)), hits])
    need(len(groups)==len(files) and len(set(paths.values()))==len(paths), 'old group count')
    for f in files:
        g = groups.pop((int(f['part']),int(f['file'])))
        need(len(g)==int(f['rows']) and all(sum(int(h[j]) for h in g)==int(f[k+'_hits'])
              for j,k in enumerate(arms)), 'old group counts')
    scores = {}
    for part, win in [(1,'calibration'), (4,'consumer')]:
        scores[win] = [sum(int(r[k])==int(r['label']) for r in rows if int(r['part'])==part) for k in arms]
        need(scores[win][:-1] == [route['windows'][win]['counts'][k][0] for k in arms[:-1]], win)
    need(route['calibrated_expert']=='expert2' and n[:2]==[1072,279], 'expert selection')
    return dict(arms=arms, rows=out, windows=n, calibrated='expert2',
                scores=scores, historical=freeze['historical'], consumer=index['windows']['consumer'],
                file_overlap_changed=index['nonempty_file_intersections']['changed_file/consumer'])


def census(data, p):
    inv = data['preflight/config/portability-inventory-v1.json']
    need(DIGEST(inv)==p['inventory_sha256'], 'inventory')
    labels = ['M00','M04','M10']
    packages = [(labels.index(x['module']),x['path']) for x in json.loads(inv)['packages'] if x['module'] in labels]
    need([v.split('/')[-1] for _,v in packages]==p['packages'], 'package order')
    names = {}
    for line in data['audit/chain_tree.tsv'].decode().splitlines():
        mode, t, blob, size, path = line.split('\t')
        if t=='blob' and path.endswith('.rs') and ('/tests/' in path or path.endswith('/tests.rs')):
            for j,(label,folder) in enumerate(packages):
                if path.startswith(folder+'/'):
                    names[DIGEST(path.encode())]=(j,label)
    counts = [sum(x==j for x,_ in names.values()) for j in range(len(packages))]
    need(counts == p['source_file_counts'], 'earlier path counts')
    return names


def later(data, archive):
    raw = lambda name: archive[name+'.json']
    dig = lambda name: DIGEST(raw(name))
    load = lambda name: json.loads(raw(name))
    p = load('phase_78_quality/projection')
    f, truth, report = (load('phase_63_test_sources/'+k) for k in ['forecast','truth','report'])
    prior = load('phase_61_incremental/predictions')
    score = load('phase_61_incremental/scores')
    need(f['origin']==score['prediction_pin']==dig('phase_61_incremental/predictions') and
         report['forecast']==dig('phase_63_test_sources/forecast') and f['queries']==p['query_digest_only']
         and f['metadata']==p['filters_reported'] and report['independent'] is False and
         report['release']=='NO_UPDATE', 'archive links')
    need((f['primary'],f['reference'])==('quadratic3','lexical3') and
         prior['training_sizes']==[540,465,371] and prior['file_counts']==[57,56,54] and
         not score['future_window'] and score['tasks']==784 and score['files']==87, 'training')
    for curve in prior['curves'].values():
        need([(r['generation'],r['n'],len(r['prediction'])) for r in curve]==
             [(1,540,784),(2,1005,784),(3,1376,784)], 'development predictions')
    names = census(data,p)
    predictions = f['predictions']
    arms = sorted(predictions)
    need(len(truth)==546 and len(arms)==20 and all(len(v)==546 and set(v)<=set(range(3))
         for v in predictions.values()), 'later dimensions')
    need(predictions['best_single']==predictions['expert1'], 'best_single identity')
    keys = sorted(set(h for h,_ in truth))
    need(len(keys)==len(p['later']['files'])==85, 'test groups')
    groups = [[] for _ in keys]
    rows = []
    for i,(h,y) in enumerate(truth):
        pkg,label = names[h]
        need(y==label, 'path mapping')
        j = keys.index(h)
        hits = ''.join(str(int(predictions[k][i]==y)) for k in arms)
        groups[j].append(hits)
        rows.append([j,hits])
    info = []
    pkg_ids, label_ids = {}, {}
    for h,g,expected in zip(keys,groups,p['later']['files']):
        pkg,label = names[h]
        tabs = []
        for left,right in p['pairs']:
            i,j = arms.index(left),arms.index(right)
            tabs.append([sum(v[i]+v[j]==pair for v in g) for pair in ('11','10','01','00')])
        need([pkg,label,len(g),tabs]==expected, 'archived per-file pairing')
        info.append([pkg_ids.setdefault(pkg,len(pkg_ids)), label_ids.setdefault(label,len(label_ids))])
    hits = {k:sum(int(v[j]) for _,v in rows) for j,k in enumerate(arms)}
    need(hits==p['later']['arm_hits']=={k:m['n'] for k,m in report['metrics'].items()}, 'later totals')
    historical, hold = [load('phase_82_quality/'+k) for k in ['historical','hold']]
    need(hold['observed_windows']==historical['eligible_new_windows']==0 and
         historical['decision']==hold['decision']=='HOLD', 'independence')
    return dict(arms=arms, rows=rows, groups=info, primary=f['primary'], reference=f['reference'],
                filters=f['metadata'], forecast_origin=f['origin'], queries=f['queries'], public=p['public'],
                phase82=historical['panels']['phase63'], stops=hold['stops'])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=HERE.parents[1])
    ap.add_argument('--private78',type=Path)
    ap.add_argument('--private82',type=Path)
    ap.add_argument('--stream',action='store_true')
    a = ap.parse_args()
    local = {}
    for k,v in pins('pins.json',LOCAL).items():
        local[k] = (a.root/k).read_bytes()
        need(DIGEST(local[k])==v,k)
    archive = {}
    ref = pins('private_pins.json',PRIVATE)
    if a.stream:
        supplied = json.load(sys.stdin)
        need(set(supplied)==set(ref),'unknown inputs')
        source = {k:v.encode() for k,v in supplied.items()}
    else:
        need(a.private78 and a.private82,'two private roots required')
        source = {k:((a.private82 if k.startswith('phase_82_') else a.private78)/HEPTA/k).read_bytes() for k in ref}
    for k,b in source.items():
        r = ref[k]
        need(len(b)==r['bytes'] and DIGEST(b)==r['sha256'] and
             sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==r['blob'], k)
        archive[k] = b
    if set(archive)==set(ref):
        for folder in ['phase_78_quality/', 'phase_82_quality/']:
            digest = {row.split()[1]:row.split()[0] for row in
                      archive[folder+'SHA256SUMS'].decode().splitlines()}
            for key,b in archive.items():
                if key.startswith(folder) and not key.endswith('SHA256SUMS'):
                    need(digest[key.split('/')[1]] == DIGEST(b), 'published sums')
        text = archive['phase_78_quality/extract.py'].decode()
        linked, = [json.loads(s[5:]) for s in text.splitlines() if s.startswith('PINS=')]
        for i,name in enumerate(('phase_47_model','phase_61_incremental','phase_63_test_sources')):
            for key,b in archive.items():
                if key.startswith(name+'/'):
                    need(linked['abc'[i]+'/'+key.split('/')[1]]==DIGEST(b),'published links')
    a47 = json.loads(archive['phase_47_model/result.json'])
    need(a47['historical_only'] and a47['decision']=='NO_UPDATE','phase47')
    early = old(local)
    early['phase47'] = {k:a47[k] for k in ('both','composed_only','expert1_only','neither','macro_pp',
              'micro_pp','drop_file_macro_pp','drop_file_micro_pp','paired_ceiling','three_expert_ceiling')}
    late = later(local,archive)
    p7 = json.loads(local['stage7/prereg/status.json'])
    p11 = json.loads(local['stage11/prospective/status.json'])
    need(p7['new_clusters']==p11['prospective_tasks_admitted']==0 and p7['decision']=='NO_UPDATE'
         and not p11['independently_authenticated'], 'earlier registrations')
    print(json.dumps(dict(consumer=early, later=late, local=LOCAL, private=PRIVATE),
                     sort_keys=True,separators=(',',':')))


if __name__ == '__main__':
    main()
