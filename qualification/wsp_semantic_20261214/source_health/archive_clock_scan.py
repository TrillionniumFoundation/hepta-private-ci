"""Find the newest valid quote and existing label times, without publishing values.

Configured source roots only. No network request, training, native command,
service operation or production write. All research output stays isolated.
"""
import base64,hashlib,json,os,resource,stat,sys,time,zlib
from pathlib import Path
from datetime import datetime,timezone
SHA=lambda b:hashlib.sha256(b).hexdigest()
CONFIG=Path('/home/alex/.config/heptatrader-laya-resident/b7ac48c539ce1962445c247a39b1c95ffb283d37ec4cb550df86c413f941187b.json')
CONFIG_SHA='4428063fc149344022ff55e33bfabedac98e7ef5324cd2ccc64a6b6003259bf9'
PINS={'shadow_source.py':'d129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6',
      'feed_health.py':'32d9f7d9908128a928fac7cfa613d48e50c8fc8ad9a58ee338a208a1bfdc7392',
      'resident_feed.py':'8a4f2bcf460c82cbf7045edbe8e4770e7a543a00f53609c7b68deaee18f12e1c'}
def utc(t):return datetime.fromtimestamp(t/1000,timezone.utc).isoformat()if t is not None else None
def bounded(path,cap):
    s=path.stat();assert stat.S_ISREG(s.st_mode)and s.st_size<=cap
    return path.read_bytes()
def main():
    started=int(time.time()*1000);tic=time.monotonic();raw=bounded(CONFIG,1048576);assert SHA(raw)==CONFIG_SHA
    c=json.loads(raw);release=Path(c['runtime_directory'])/'learn'
    for name,sha in PINS.items():assert SHA((release/'laya_cell'/name).read_bytes())==sha
    sys.path.insert(0,str(release))
    from laya_cell.shadow_source import read_source,strict,digest
    out=Path('/home/alex/work/wsp-r18-c4e-source-health/clock-v1');out.mkdir(parents=True,exist_ok=False,mode=0o700)
    feed=Path(c['feed_directory']);paths=sorted(feed.glob('segment-*/quotes.jsonl'));assert len(paths)<=5000
    catalog=[];errors=[]
    for path in paths:
        try:
            with path.open('rb')as f:
                s=os.fstat(f.fileno());assert stat.S_ISREG(s.st_mode)and s.st_size<=64*1024**2
                head=f.readline(65537);f.seek(max(0,s.st_size-131074));tail=f.read(131074)
            assert len(head)<=65536
            header=strict(head);complete_tail=tail[:tail.rfind(b'\n')+1];last=strict(complete_tail.splitlines()[-1])
            for event in [header,last]:assert event['sha256']==digest({k:v for k,v in event.items()if k!='sha256'})
            assert header['kind']=='HEADER'and header['sequence']==0 and header['previous']=='0'*64
            assert header['data']['period_sha256']==c['period_sha256']
            catalog.append(dict(path=str(path),bytes=s.st_size,head_at_ms=header['at_ms'],last_at_ms=last['at_ms'],
                ended=last['kind']=='END',last_record_sha256=last['sha256'],header_sha256=header['sha256']))
        except Exception as e:errors.append(dict(path=str(path),stage='endpoints',reason=str(e)[:120],error_type=type(e).__name__))
    # Unended files cannot use an immutable END timestamp as an upper bound.
    ordered=sorted(catalog,key=lambda r:(not r['ended'],r['last_at_ms']),reverse=True)
    latest=None;verified=[];skipped=0;read_bytes=0;latest_received=None
    for k,row in enumerate(ordered):
        if latest and row['ended']and row['last_at_ms']<latest['observed_at_ms']:
            skipped+=1;continue
        path=Path(row['path']);read_bytes+=path.stat().st_size
        assert read_bytes<=2*1024**3,'SOURCE_SCAN_BYTES_BOUND'
        try:
            header,quotes,prefix=read_source(path)
            assert header['period_sha256']==c['period_sha256']
            record={'path':str(path),'prefix':prefix,'quote_count':len(quotes)}
            if quotes:
                q=max(quotes,key=lambda q:(q['t'],q['known_at_ms']))
                record.update(last_observed_at_ms=q['t'],last_received_at_ms=q['known_at_ms'])
                candidate=dict(source_path=str(path),observed_at_ms=q['t'],received_at_ms=q['known_at_ms'],
                    source_prefix_sha256=prefix['sha256'],source_chain_head=prefix['chain_head'],prefix_bytes=prefix['bytes'],
                    observed_at_utc=utc(q['t']),received_at_utc=utc(q['known_at_ms']))
                if latest is None or candidate['observed_at_ms']>latest['observed_at_ms']:latest=candidate
                actual_received=max(quotes,key=lambda q:q['known_at_ms'])
                if latest_received is None or actual_received['known_at_ms']>latest_received:
                    latest_received=actual_received['known_at_ms']
            verified.append(record)
        except Exception as e:errors.append(dict(path=str(path),stage='full_chain',reason=str(e)[:120],error_type=type(e).__name__))
        if k%500==0:print('PROGRESS',json.dumps(dict(full_chains=len(verified),source_bytes=read_bytes,last_quote_ms=None if latest is None else latest['observed_at_ms'])),flush=True)
    end_paths=sorted(feed.glob('segment-*/quotes.jsonl'));new_paths=[str(p)for p in end_paths if p not in paths]
    # Existing dataset metadata only; no labels or scores are used for selection.
    dataset_records=[];dataset_errors=[];last_label={};last_frozen=None;dataset_bytes=0
    datasets=sorted((Path(c['control_directory'])/'datasets').glob('*.json'));assert len(datasets)<=512
    for path in datasets:
        try:
            raw=bounded(path,64*1024**2);dataset_bytes+=len(raw);assert dataset_bytes<=1024**3
            ds=strict(raw);assert digest(ds)==path.stem,'DATASET_FILENAME_IDENTITY'
            frozen=ds['frozen_at_ms'];assert type(frozen)is int
            rec=dict(dataset_id=path.stem,sha256=SHA(raw),bytes=len(raw),frozen_at_ms=frozen,samples=len(ds['samples']))
            latest_by_horizon={}
            for s in ds['samples']:
                if s.get('input_gap'):continue
                anchor=s['anchor_ms'];known=s['known_at_ms']
                for index,horizon in enumerate((300,900)):
                    o=s['outcome_receipts'][index]
                    if s['label_reasons'][index]!='OBSERVED'or s['targets'][index]is None or not isinstance(o,dict):continue
                    observed=o['observed_at_ms'];available=o['available_at_ms']
                    if not(anchor<=known<=frozen and anchor+horizon*1000<=observed<=anchor+horizon*1000+5000 and observed<=available<=frozen):continue
                    item=dict(anchor_ms=anchor,outcome_observed_at_ms=observed,outcome_available_at_ms=available,
                        anchor_utc=utc(anchor),outcome_observed_utc=utc(observed),outcome_available_utc=utc(available),
                        dataset_id=path.stem,dataset_sha256=rec['sha256'],outcome_receipt_sha256=digest(o))
                    key=str(horizon)
                    if key not in latest_by_horizon or observed>latest_by_horizon[key]['outcome_observed_at_ms']:latest_by_horizon[key]=item
                    if key not in last_label or observed>last_label[key]['outcome_observed_at_ms']:last_label[key]=item
            rec['latest_observed_labels']=latest_by_horizon;dataset_records.append(rec)
            if last_frozen is None or frozen>last_frozen['frozen_at_ms']:last_frozen=rec
        except Exception as e:dataset_errors.append(dict(path=str(path),reason=str(e)[:120],error_type=type(e).__name__))
    private=dict(source_catalog=catalog,verified_sources=verified,endpoint_or_chain_errors=errors,
                 dataset_catalog=dataset_records,dataset_errors=dataset_errors)
    private_bytes=json.dumps(private,sort_keys=True,separators=(',',':')).encode();(out/'clock_catalog.private.json').write_bytes(private_bytes)
    result=dict(schema='hepta.wsp.fresh-quote-label-clock-audit.v1',complete=True,read_only=True,network_requests=0,
        started_at_ms=started,started_at_utc=utc(started),finished_at_utc=utc(int(time.time()*1000)),
        config_sha256=CONFIG_SHA,source_sha256=PINS,configured_completed_history_sources=c.get('completed_history_sources',[]),
        source_files_at_start=len(paths),authenticated_endpoints=len(catalog),full_chains_verified=len(verified),
        ended_older_files_bounded_without_full_reparse=skipped,source_bytes_fully_read=read_bytes,
        source_errors=errors,new_paths_during_scan=new_paths,latest_valid_quote=latest,
        latest_receipt_ms_among_verified_sources=latest_received,
        no_newer_valid_quote_in_observed_complete_prefixes=not errors and not new_paths,
        proof_scope='Every unended source and every source whose authenticated last record could contain a quote newer than the incumbent was passed through the unmodified strict chain/authority parser. An older ended valid chain cannot contain a quote after its last record under that parser. Active sources are observed prefixes, not an atomic global snapshot.',
        last200_status_may_report_unknown_while_older_quote_exists=True,
        datasets_scanned=len(datasets),dataset_bytes=dataset_bytes,dataset_errors=dataset_errors,
        last_existing_observed_label_by_horizon=last_label,last_frozen_dataset=last_frozen,
        label_scope='Existing immutable dataset IDs and temporal receipt contracts; no label values published, no new class predictions, and source-prefix contents for all historical datasets were not revalidated in this pass.',
        private_catalog_sha256=SHA(private_bytes),seconds=time.monotonic()-tic,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        production_writes=False,market_actions=False)
    raw=(json.dumps(result,indent=2)+'\n').encode();(out/'result.json').write_bytes(raw)
    print('RESULT',SHA(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)
if __name__=='__main__':main()
