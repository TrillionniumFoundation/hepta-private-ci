"""Metadata-only durable execution ledger updates; this tool never launches science."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
LEDGER = HERE/'EXECUTION_LEDGER_ROG.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    request = json.load(sys.stdin)
    action, seed = request['action'], int(request['seed'])
    ledger = json.loads(LEDGER.read_text())
    row = ledger['seeds'][str(seed)]
    if action == 'prepare':
        order = [11,29,47,71,101]
        position = order.index(seed)
        if position:
            previous = ledger['seeds'][str(order[position-1])]
            if not previous.get('collection_recorded') or 'audit_receipt' not in previous:
                raise ValueError('previous seed must be terminal, collected or explicitly missing, and audited')
        if row['status'] == 'not_submitted':
            row['status'] = 'dispatch_intent'
        elif row['status'] != 'dispatch_intent':
            raise ValueError('a recorded scientific job must only be reconciled by its original identity')
    elif action == 'submitted':
        receipt = request['receipt']
        if row.get('job_id') and row['job_id'] != receipt['job']['id']:
            raise ValueError('different scientific job identity rejected')
        row.update(status='submitted',science_submission_count=1,job_id=receipt['job']['id'],
                   launch_receipt=receipt)
    elif action == 'collect':
        status = request['status']
        if status['job_id'] != row['job_id'] or status['state'] not in ('succeeded','failed','cancelled','terminated'):
            raise ValueError('authoritative terminal job required')
        if not status.get('output_complete') or not status.get('terminal_publication_confirmed'):
            raise ValueError('terminal logs must be complete and durably confirmed')
        row['terminal_status'] = status
        canonical = Path(row['canonical_artifact'])
        source = Path(row['output_directory'])/canonical.name
        if source.exists():
            raw = source.read_bytes()
            if len(raw) > ledger['limits']['artifacts_bytes']:
                raise ValueError('artifact size exceeds sealed limit')
            with zipfile.ZipFile(source) as archive:
                names = archive.namelist()
                if len(names)!=4 or set(names)!={'RESULTS.json','TRACE.json','PARAMETERS.npz','OUTPUTS.npz'}:
                    raise ValueError('scientific artifact member inventory differs')
                result = json.loads(archive.read('RESULTS.json'))
                if (result['seed']!=seed or result['protocol_sha256']!=ledger['protocol_sha256']
                    or result['frozen_commit']!=ledger['authorized_frozen_commit']):
                    raise ValueError('scientific result identity differs')
                if result['source_sha256'] != ledger['source_sha256']:
                    raise ValueError('scientific source map differs')
                if result['output_sha256']!={name:sha(archive.read(name)) for name in names if name!='RESULTS.json'}:
                    raise ValueError('scientific payload integrity differs')
            canonical.parent.mkdir(parents=True,exist_ok=True)
            if canonical.exists():
                if canonical.read_bytes()!=raw:
                    raise ValueError('existing canonical artifact differs; no overwrite')
            else:
                with canonical.open('xb') as target:
                    target.write(raw)
            row.update(artifact_sha256=sha(raw),artifact_bytes=len(raw),
                scientific_status=result['status'],optimizer_status=result.get('optimizer_status'),
                compute_envelope=result['compute_envelope'],status='collected')
        else:
            row.update(status='terminal_without_artifact',artifact_missing=True)
        row['collection_recorded'] = True
    elif action == 'audited':
        path = Path(request['path'])
        report = json.loads(path.read_text())
        found = [entry for entry in report['seeds'] if entry['seed']==seed]
        if len(found)!=1:
            raise ValueError('unique seed audit receipt required')
        audit = found[0]
        row['audit_receipt'] = dict(path=str(path),sha256=sha(path.read_bytes()),status=audit['status'],
            passed=audit.get('audit',{}).get('passed'),
            eligible_for_complete_aggregate=audit['eligible_for_complete_aggregate'])
        if all(entry.get('collection_recorded') and 'audit_receipt' in entry for entry in ledger['seeds'].values()):
            ledger['all_five_terminal_and_audited'] = True
    else:
        raise ValueError('unknown metadata operation')
    temporary = LEDGER.with_name(LEDGER.name+'.tmp')
    temporary.write_text(json.dumps(ledger,indent=2,sort_keys=True)+'\n')
    temporary.replace(LEDGER)
    print(json.dumps(dict(seed=seed,status=row['status'],job_id=row.get('job_id'),
        artifact_sha256=row.get('artifact_sha256'),scientific_status=row.get('scientific_status'),
        optimizer_status=row.get('optimizer_status'),ledger_sha256=sha(LEDGER.read_bytes()),
        argv=row['argv'] if action=='prepare' else None)))


if __name__ == '__main__':
    main()
