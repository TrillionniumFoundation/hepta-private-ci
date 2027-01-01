"""Build and measure a private cloud preparation packet; never launch it."""
from pathlib import Path
import zipfile
import common as c


def main():
    source = c.HERE.parent/'generator_recovery/original_confirmation64'
    identity = c.load(source/'source_closure/SOURCE_IDENTITY.json')
    records = {}
    payloads = {}
    for name, pin in identity['files'].items():
        payloads['source_closure/'+name] = c.check(source/'source_closure'/name, pin)
    payloads['source_closure/SOURCE_IDENTITY.json'] = (source/'source_closure/SOURCE_IDENTITY.json').read_bytes()
    payloads['fresh_interfaces_4304.py'] = (source/'fresh_interfaces_4304.py').read_bytes()
    models = c.load(c.HERE/'CONFIRMATION_MODELS.json')
    for model in models['models'].values():
        payloads[model['file']] = c.check(c.HERE/model['file'], model)
    for name in ('KNOWN4496.private.jsonl', 'CONFIRMATION_MODELS.json', 'HISTORY_RECEIPT.json',
                 'CONFIRMATION_PLAN.zh.md', 'CONFIRMATION_DESIGN.json', 'root_eval.py'):
        payloads[name] = (c.HERE/name).read_bytes()
    p = c.load(c.HERE/'PROTOCOL.json')
    for name in ('value_core.py', 'exact_graph.py'):
        path = Path(p['prior_root'])/'margin_repair/pinned_source'/name
        payloads['evaluator/'+name] = c.check(path, p['dependency_sources'][str(path)])
    for name, raw in payloads.items():
        records[name] = c.pin(raw)
    packet = c.HERE/'CLOUD_MATERIALS_V1.private.zip'
    with packet.open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for name, raw in sorted(payloads.items()):
                archive.writestr(name, raw)
            archive.writestr('MATERIALS_MANIFEST.json', c.encoded(records))
    assert packet.stat().st_size < 8*1024**2
    with zipfile.ZipFile(packet) as archive:
        assert archive.testzip() is None
        for name, pin in records.items():
            assert c.pin(archive.read(name)) == pin
    report = dict(schema='hepta.root-policy-edit.cloud-materials.v1', materials_only=True,
        jobs_launched=0, entropy_calls=0, new_worlds=0, executable_worker_qualification=False,
        files=len(records), uncompressed_payload_bytes=sum(v['bytes'] for v in records.values()),
        archive=c.pin(packet.read_bytes()), private_input_8MiB_pass=True,
        CPU45s_and_AS1GiB_not_yet_measured=True, source=records)
    c.save(c.HERE/'CLOUD_MATERIALS_RECEIPT.json', report)
    print({k: v for k, v in report.items() if k != 'source'})


if __name__ == '__main__':
    main()
