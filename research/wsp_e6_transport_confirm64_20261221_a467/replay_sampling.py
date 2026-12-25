"""Reconstruct the sealed second tape's publics only; acquire no entropy."""
from pathlib import Path
import importlib.util
import json
import time
import numpy as np
import generate_confirmation as g

HERE=Path(__file__).resolve().parent


def run():
    start,cpu=time.monotonic(),time.process_time();root=HERE/'fresh_generation';gen=root/'generation'
    raw=g.read(root/'PROTOCOL.json');assert g.pin(raw)['sha256']=='587b7acb6447ae709f25ca5feb49828d5969fac5a6014f2ffd82cd51fef33c3a'
    p=json.loads(raw)
    for name,pin in p['inputs'].items():g.read(Path(name),pin)
    manifest={x['name']:x for x in json.loads(g.read(gen/'OUTPUT_MANIFEST.json'))}
    def sealed(name):return g.read(gen/name,{k:manifest[name][k] for k in ('bytes','sha256')})
    tape=sealed('ENTROPY_TAPE.bin');assert len(tape)==131072
    known=frozenset(json.loads(line) for line in g.read(Path(p['known_history'])).decode().splitlines())
    assert len(known)==4432
    spec=importlib.util.spec_from_file_location('original_confirmation_interfaces',p['interfaces'])
    wrapper=importlib.util.module_from_spec(spec);spec.loader.exec_module(wrapper)
    I=wrapper.load_interfaces(np,root=Path(p['source_root']))
    d={'namespace':p['namespace'],'prior_distances':I.ctx.protocol['prior_distances']}
    counts={'rng_choice_calls':0};rows=[];log=[]
    for domain_index,split in enumerate(('iid','ood')):
        domain=I.ctx.protocol['train_domain' if split=='iid' else 'ood_domain'];accepted=0
        for slot in range(4096):
            offset=(domain_index*4096+slot)*16
            rng=np.random.default_rng(int.from_bytes(tape[offset:offset+16],'big',signed=False))
            assert type(rng.bit_generator) is np.random.PCG64
            public=I.draw(d,I.ctx,domain,wrapper._CountedRng(rng,counts),split,slot)
            signature=I.signature(public);old=signature in known
            log.append(dict(split=split,slot=slot,accepted=not old,historical_match=old,signature=signature,public=public))
            if old:continue
            rows.append(dict(split=split,index=accepted,global_index=len(rows),slot=slot,signature=signature,public=public))
            accepted+=1
            if accepted==32:break
        assert accepted==32
    row_raw=g.jb(rows);log_raw=b''.join(g.jb(x) for x in log)
    assert row_raw==sealed('ALL64_PUBLICS_BEFORE_GRAPHS.json')
    assert log_raw==sealed('PROPOSALS.jsonl')
    assert len(rows)==64 and not ({x['signature'] for x in rows}&known)
    out=dict(completed=True,scope='read-only deterministic replay of the existing sealed tape, not another statistical batch',
        protocol=g.pin(raw),source=g.pin(Path(__file__).read_bytes()),tape=g.pin(tape),
        public_bytes_exact=True,proposal_log_bytes_exact=True,history_count=len(known),
        replayed_existing_worlds=len(rows),proposals=len(log),choices=counts['rng_choice_calls'],
        new_entropy_calls=0,new_worlds=0,new_graph_calls=0,new_Actor_predict_calls=0,new_fit_steps=0,
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    g.create(HERE/'SAMPLING_REPLAY_REVIEW.json',g.jb(out));print(json.dumps(out),flush=True)


if __name__=='__main__':run()
