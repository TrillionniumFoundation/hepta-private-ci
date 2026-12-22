"""Freeze largest-development-state resource cases, jobs and material inputs."""
import gzip
import zipfile
import common as c


def main():
    p = c.load(c.HERE/'PROTOCOL.json')
    index = c.load(c.HERE/'AUDIT_INPUT_MANIFEST.json')
    own = c.load(c.HERE/'INPUT_MANIFEST.json')
    selected = c.load(c.HERE/'SELECTED.json')['selections']
    names = sorted({v['candidate'] for v in selected.values()})
    actions = {name: gzip.decompress((c.HERE/'fit_v1'/name/'ACTIONS.u8.gz').read_bytes()) for name in names}
    spans, offset = {}, 0
    for case in own['cases']:
        spans[case['name']] = (offset, offset+case['states'])
        offset += case['states']
    chosen = sorted(index['cases'], key=lambda x: (-x['states'], x['name']))[:32]
    mc, core, graph, interface = c.source_modules(p)
    reader = mc.Reader(p['archive_path'], index)
    rows = []
    archive_path = c.HERE/'QUALIFICATION_CASES32.private.zip'
    with archive_path.open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for case in chosen:
                reader.clear_world_cache()
                raw = reader.raw(case['world'])
                world_name = 'worlds/'+case['name']+'.json.gz'
                archive.writestr(world_name, raw)
                start, end = spans[case['name']]
                all_actions = {name: value[start:end] for name, value in actions.items()}
                all_actions.update({name: reader.raw(case['baselines'][name]['actions']) for name in ('e6', 'r3')})
                records = {}
                for name, value in all_actions.items():
                    path = 'actions/'+case['name']+'/'+name+'.u8'
                    archive.writestr(path, value)
                    records[name] = dict(file=path, **c.pin(value))
                rows.append(dict(name=case['name'], states=case['states'], world=world_name,
                                 world_identity=c.pin(raw), actions=records))
            archive.writestr('INDEX.json', c.encoded(dict(cases=rows)))
    reader.assert_stable()
    reader.close()
    inputs = {'materials.zip': c.pin((c.HERE/'CLOUD_MATERIALS_V1.private.zip').read_bytes()),
              'cases.zip': c.pin(archive_path.read_bytes())}
    assert all(x['bytes'] <= 4*1024**2 for x in inputs.values())
    assert sum(x['bytes'] for x in inputs.values()) < 8*1024**2
    jobs = {}
    for phase in ('generation', 'evaluation'):
        for size in (8, 16, 32):
            key = phase+'_'+str(size)
            job = dict(schema='hepta-neuron-development-qualification-v1',
                request_id='wsp-neuron-a467-local-'+key+'-v1', phase=phase, batch_size=size, inputs=inputs)
            c.save(c.HERE/'qualification_jobs'/key/'job.json', job)
            jobs[key] = c.pin((c.HERE/'qualification_jobs'/key/'job.json').read_bytes())
    protocol = dict(schema='hepta-neuron-development-resource-qualification-v1',
        worker=c.pin((c.HERE/'cloud_worker.py').read_bytes()), inputs=inputs, jobs=jobs,
        ordering='descending original development state count, tie by original name; no utility criterion',
        states_by_batch={str(size): sum(x['states'] for x in rows[:size]) for size in (8,16,32)},
        admissible_for_formal_batch=dict(both_phases_complete=True, all_identity_checks_pass=True,
            CPU_seconds_max=36, wall_seconds_max=48, peak_rss_bytes_max=768*1024**2,
            result_bytes_max=3*1024**2),
        selection='largest qualified size before confirmation entropy; control-plane cost included separately',
        unknown_request_rule='inspect/collect original request and immutable identity only; never allocate a replacement key',
        new_worlds=0, entropy_calls=0, production_adoption=False)
    c.save(c.HERE/'QUALIFICATION_PROTOCOL.json', protocol)
    print(dict(protocol=c.pin((c.HERE/'QUALIFICATION_PROTOCOL.json').read_bytes()), inputs=inputs))


if __name__ == '__main__':
    main()
