"""Audit saved outputs and package exact bytes; no Actor, optimizer, DP, or sampler."""
from pathlib import Path
import gzip,hashlib,json,os,time,zipfile

ROOT=Path('/tmp/wsp0b80-epoch241-rog-v1')
NAME='Hepta_Fixed241_Same_Epoch_Replay_20261221_0b80.private.zip'

def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def main():
    started=time.monotonic();p=json.loads((ROOT/'PROTOCOL.json').read_bytes())
    cases=json.loads((ROOT/'INPUT_MANIFEST.json').read_bytes())['cases']
    out=Path(p['output']);result=json.loads((out/'RESULT.json').read_bytes())
    assert result['completed'] and result['worlds_completed']==241
    assert result['counts']['actor_started']==result['counts']['actor_completed']==210800
    assert result['counts']['gate_calls']==316200
    assert result['value_counts']['combined_backward_passes']==2410
    manifest=json.loads((out/'OUTPUT_MANIFEST.json').read_bytes())
    assert len({x['name'] for x in manifest})==len(manifest)
    for entry in manifest:
        assert identity((out/entry['name']).read_bytes())=={k:entry[k] for k in ('bytes','sha256')}
    assert {str(x.relative_to(out)) for x in out.rglob('*') if x.is_file()}=={x['name'] for x in manifest}|{'OUTPUT_MANIFEST.json','RESULT.json'}
    archives={}
    def raw(ref):
        if ref.get('entry'):
            if ref['path'] not in archives:archives[ref['path']]=zipfile.ZipFile(ref['path'])
            data=archives[ref['path']].read(ref['entry'])
        else:data=Path(ref['path']).read_bytes()
        assert identity(data)==ref['pin']
        return gzip.decompress(data) if ref.get('gzip') else data
    checks={'forward50_words':0,'x85_words':0,'gate_q6_words':0,'action_bytes':0,'exact_value_strings':0,'world_input_bytes':0}
    for case in cases:
        folder=out/case['output_name'];n=case['states'];h=case['history']
        assert json.loads(gzip.decompress((folder/'ORIGINAL_INPUTS.json.gz').read_bytes()))==json.loads(raw(case['world']))
        checks['world_input_bytes']+=(folder/'ORIGINAL_INPUTS.json.gz').stat().st_size
        x=gzip.decompress((folder/'E6_X85.f64le.gz').read_bytes());assert len(x)==n*85*8 and x==raw(case['historical_x85'])
        checks['x85_words']+=n*85
        for arm in ('e6','r3','lp_linf','bp_relu','bp_linear'):
            action=(folder/(arm+'_ACTIONS.u8')).read_bytes();assert len(action)==n and action==raw(h[arm]['actions'])
            checks['action_bytes']+=n
            if arm in ('e6','r3'):
                new=gzip.decompress((folder/(arm+'_FORWARD50.f64le.gz')).read_bytes());assert len(new)==n*50*8
                if h[arm].get('forward'):
                    assert new==raw(h[arm]['forward']);checks['forward50_words']+=n*50
            else:
                new=gzip.decompress((folder/(arm+'_Q6.f64le.gz')).read_bytes());assert len(new)==n*6*8 and new==raw(h[arm]['q6'])
                checks['gate_q6_words']+=n*6
            for law in ('independent','learned'):
                new=json.loads(gzip.decompress((folder/(arm+'_'+law+'_VALUES.json.gz')).read_bytes()))['values_exact']
                old=json.loads(raw(h[arm]['values'][law]))['values_exact']
                assert len(new)==n and new==old;checks['exact_value_strings']+=n
    for archive in archives.values():archive.close()
    for path,pin in p['inputs'].items():assert identity(Path(path).read_bytes())==pin
    audit={'schema':'fixed241-saved-byte-audit-v1','all_output_manifest_entries_verified':len(manifest),
        'complete_output_file_inventory_verified':True,'new_actor_calls':0,'new_DP_passes':0,
        'new_worlds':0,'saved_output_and_historical_byte_comparisons':checks,
        'all_available_f64_comparison_bytes_identical':True,'all_actions_identical':True,
        'all_canonical_exact_value_strings_identical':True,
        'historical_R3_forward_unavailable_development_worlds':177,
        'protocol':identity((ROOT/'PROTOCOL.json').read_bytes()),'result':identity((out/'RESULT.json').read_bytes()),
        'wall_seconds':time.monotonic()-started}
    with (ROOT/'SAVED_OUTPUT_AUDIT.json').open('xb') as f:f.write(encoded(audit))
    dependencies={'schema':'fixed241-library-dependencies-v1','inputs_embedded':False,
        'input_manifest':identity((ROOT/'INPUT_MANIFEST.json').read_bytes()),
        'packages':[
            {'file_name':'Hepta_Root_Aware_Three_Arm_Development_Full_Reproduction_20261221_0b80.private.zip',
             'file_id':'file_00000000642081f5bf7cab445d12ffa7',
             'library_file_id':'libfile_fde3_f-c2c42d05e7108191b94155095d05ec1e_8da960a3c0b48191a74898256d846263',
             'bytes':65373067,'sha256':'f202fb81f1707f7d42e0c3fae8dea48bec0a16e1480d21f1ceb5679a71c9848f'},
            {'file_name':'Hepta_Root_Aware_Fresh64_Five_Arm_Full_Reproduction_20261221_0b80.private.zip',
             'file_id':'file_00000000a38081f58854adf86fc56b04',
             'library_file_id':'libfile_fde3_f-0708e0252d3c8191878a2b91fb26e3e7_8da960a3c0b48191a74898256d846263',
             'bytes':16552775,'sha256':'78992f33b2e59c1b79c6142e08e624ff8e9d2b23b2b9e6a55a601dd1d0130cd1'}],
        'raw_world_copies':'Omitted only copied ORIGINAL_INPUTS.json.gz; restore via original per-case world refs and pinned Library dependencies.',
        'new_actor_raw_bytes':'All241 E6 and R3 complete50-word forwards retained losslessly, including original177 R3 first full saved forward.'}
    with (ROOT/'LIBRARY_DEPENDENCIES.json').open('xb') as f:f.write(encoded(dependencies))
    chosen={n:ROOT/n for n in ('run.py','prepare.py','audit_and_package.py','PROTOCOL.json','NUMERIC_PROFILE.json',
        'INPUT_MANIFEST.json','PREPARATION_RECEIPT.json','SAVED_OUTPUT_AUDIT.json','LIBRARY_DEPENDENCIES.json')}
    omitted=[]
    for path in sorted(out.rglob('*')):
        if not path.is_file():continue
        logical='output/'+str(path.relative_to(out))
        if path.name=='ORIGINAL_INPUTS.json.gz':omitted.append({'name':logical,**identity(path.read_bytes())})
        else:chosen[logical]=path
    rows=[];written=set();logical_bytes=0
    destination=ROOT/NAME
    with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,path in sorted(chosen.items()):
            data=path.read_bytes();pin=identity(data);logical_bytes+=len(data);blob='objects/'+pin['sha256']
            rows.append({'name':name,'object':blob,**pin})
            if pin['sha256'] not in written:z.writestr(blob,data);written.add(pin['sha256'])
        index={'schema':'fixed241-exact-byte-content-addressed-bundle-v1','files':rows,
            'omitted_exact_copies_of_original_inputs':omitted,'logical_bytes':logical_bytes,
            'restoration':'For each files row, verify object sha256/bytes then restore its logical name. Inputs use LIBRARY_DEPENDENCIES and INPUT_MANIFEST.'}
        z.writestr('BUNDLE_MANIFEST.json',encoded(index))
    archive_pin=identity(destination.read_bytes())
    with zipfile.ZipFile(destination) as z:
        back=json.loads(z.read('BUNDLE_MANIFEST.json'));assert back==index
        for row in rows:assert identity(z.read(row['object']))=={k:row[k] for k in ('bytes','sha256')}
    receipt={'archive':{'path':str(destination),**archive_pin},'logical_files':len(rows),'unique_objects':len(written),
        'logical_bytes':logical_bytes,'omitted_copied_world_inputs':len(omitted),'archive_members_verified':True,
        'audit':identity((ROOT/'SAVED_OUTPUT_AUDIT.json').read_bytes()),'packaging_wall_seconds':time.monotonic()-started}
    with (ROOT/'ARCHIVE_RECEIPT.json').open('xb') as f:f.write(encoded(receipt))
    os.chmod(destination,0o444)
    print(json.dumps({'audit':audit,'receipt':receipt}),flush=True)

if __name__=='__main__':main()
