"""Verify the committed canonical result bytes and the inter-stage identities."""
import hashlib,json
from pathlib import Path
def need(x):
    if not x:raise ValueError('report inputs')
def main():
    here=Path(__file__).resolve().parent
    table=json.loads((here/'bindings530.json').read_bytes())
    def read(name):
        b=(here.parent/name).read_bytes()
        need(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==table.pop(name))
        return json.loads(b)if name.endswith('.json')else b.decode()
    def load(i):return read('work%d/results%d.json'%(i,i))
    s=load(519);c=read('work520/public520.json');u=read('work521/lane521.txt')
    m=load(523);n=load(524);d=load(525);t=load(526);j=load(527);h=load(528);a=load(529);f=read('work529/stage529.json')
    need(not table and 'Ran 8 tests' in u and u.rstrip().endswith('OK'))
    need(sum(x['piece_roundtrips']for x in s.values())==8748 and all(x['net_savings']==0 for x in s.values()))
    need(c[0]['restored']==c[1]['restored'] and c[1]['counts'][6:]==[0,0,0])
    need(sum(m['ledger_events'].values())==450 and m['totals']['switch']['charged']==531)
    need([x[:-1]for x in n['rows']]==h['rows'] and h['output_values']==n['output_values']==2621440)
    need(n['predictions']+n['retained_predictions']==h['output_comparisons']==5)
    x=d['hcsn']
    expected={r['cache']:r for r in x['rows']if r['seed']==2963}
    need(expected['cold']['encoded']==h['cold_packet']and expected['release300']['encoded']==h['warm_packet'])
    need(h['cold_packet']-h['warm_packet']==h['bytes_saved'])
    need(t['receiver_processes']==24 and t['returned_chunks']==168)
    for k in ('cold','full','striped','three_recent_partial'):
        group=t['totals'][k+'-4096']
        need([group[4],group[3],group[5]]==[x['groups'][k][v]for v in (1,2,4)])
    need(j['shared']['passed']==14 and j['hia']['native_observations']==200 and j['hia']['early_to_late']==80)
    need(not any(r['passed']for r in j['video']['runs'].values()))
    need(sum(a['profiles'].values())==a['all_rows']==832)
    need(a['maxima']['root']['ceil_times_1e30']<802*10**12)
    need(f['source_identities']==85 and f['historical_outer_passed']is False and f['range_scientific_passed']is True)
    return dict(inputs=11,joined_packet=[h['cold_packet'],h['warm_packet'],h['bytes_saved']],
            exact_output_values=h['output_values'],observed_native_returns=j['hia']['native_observations'],
            video_qualified=sum(r['passed']for r in j['video']['runs'].values()),
            finite_root_certificates=a['all_rows'],original_outer_passed=f['historical_outer_passed'])
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
