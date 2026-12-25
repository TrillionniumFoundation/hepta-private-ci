"""Source-only V split; no worker import or numerical execution."""
from pathlib import Path
import ast,difflib,hashlib,os
BASE=Path('/workspace/scratch/601614ff46a5/neuron_runtime_image_contract_v102_owned_r2/source_candidate')
HERE=Path(__file__).resolve().parent
def need(x,m):
    if not x:raise ValueError(m)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def change(t,a,b):
    need(t.count(a)==1,'one source occurrence: '+a[:80]);return t.replace(a,b)
def save(p,b):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())

def begin():
    raw=(BASE/'verify_once.py').read_bytes()
    need(pin(raw)=={'bytes':23351,'sha256':'0dc73d84783e1343e42419f53bc61e14634a5bdc65e5b618c2f3fca3978cd749'},'original V')
    t=change(raw.decode(),'import struct\n','import struct\nimport zlib\nfrom verification_scope import scope\n')
    t=change(t,"need(n <= 5000000, 'fixed exact operation cap; no continuation')",
       "need(n <= self.counts['limits']['exact_basic_operations'], 'fixed share of original operation cap')")
    fields={'normalized_edges':('9*MAX_LAW_STATES',"9*counts['expected_law_states']"),
        'policy_DP_calls':('384',"6*counts['expected_worlds']"),
        'policy_PMF_calls':('384',"6*counts['expected_worlds']"),
        'backward_row_visits':('3*MAX_LAW_STATES',"3*counts['expected_law_states']"),
        'forward_row_visits':('3*MAX_LAW_STATES',"3*counts['expected_law_states']"),
        'combined_row_visits':('MAX_LAW_STATES',"counts['expected_law_states']"),
        'combined_attribution_calls':('128',"2*counts['expected_worlds']")}
    for key in ('terminal_contributions','forward_cost_mass_contributions','created_state_cost_buckets'):
        fields[key]=('2000000',"counts['limits'][%r]"%key)
    for key,(old,new) in fields.items():t=change(t,"counts[%r] <= %s"%(key,old),"counts[%r] <= %s"%(key,new))
    return raw,t

def finish(raw,text):
    text=change(text,"    q = prepared['q']\n    evidence = FrameSink(outputs, 'VERIFICATION', 8, 3 << 20)",
        "    need(profiles['numerical_contract'] == prepared['G']['numerical_contract']\n"
        "         == prepared['E']['numerical_contract'], 'same actually observed G/E/V numerical contract')\n"
        "    q = prepared['q']\n    evidence = FrameSink(outputs, 'VERIFICATION', 8, 3 << 20)")
    text=change(text,"need(g['scientific_result']['worlds'] == e['scientific_result']['worlds'] == 64",
        "need(g['scientific_result']['worlds'] == 64")
    text=change(text,"    counts.update(exact_basic_operations=0, maximum_rational_bits=0, law_states=0,",
        "    partition, shard = scope(cfg, inputs, g, e)\n"
        "    counts.update(expected_worlds=len(shard['world_indices']), expected_law_states=shard['law_states'],\n"
        "        limits=dict(cfg['shard_verification_limits']), G_frames_verified=0,\n"
        "        exact_basic_operations=0, maximum_rational_bits=0, law_states=0,")
    text=change(text,"    return {'G': g, 'E': e, 'publics': publics['worlds'], 'q': Arithmetic(counts, budget)}",
        "    return {'G': g, 'E': e, 'publics': publics['worlds'], 'q': Arithmetic(counts, budget),\n"
        "            'partition': partition, 'shard': shard, 'selected': set(shard['world_indices'])}")
    text=change(text,"            graph, public_row = json.loads(graph_raw), prepared['publics'][wi]",
        "            axis = prepared['partition']['world_rows'][wi]\n"
        "            need(pin(graph_raw) == axis['frame'], 'all64 original G frame bytes')\n"
        "            counts['G_frames_verified'] += 1\n"
        "            if wi not in prepared['selected']:\n"
        "                continue\n"
        "            graph, public_row = json.loads(graph_raw), prepared['publics'][wi]")
    text=change(text,"            counts['law_states'] += 2*n\n            need(counts['law_states'] <= MAX_LAW_STATES, 'same frozen law-state cap')",
        "            need(n == axis['states']\n"
        "                 and pin(canonical(states))['sha256'] == axis['state_axis_sha256']\n"
        "                 and pin(canonical(masks))['sha256'] == axis['mask_axis_sha256'],\n"
        "                 'same selected whole-world state and mask axes')\n"
        "            counts['law_states'] += 2*n\n"
        "            need(counts['law_states'] <= counts['expected_law_states'], 'same fixed shard extent')")
    text=change(text,"            worlds.append(world_rows)",
        "            worlds.append({'world': wi, 'domain': graph['domain'],\n"
        "                'domain_index': graph['domain_index'], 'signature': graph['signature'],\n"
        "                'graph_sha256': graph_sha.hex(),\n"
        "                'law_results': {law: {model: {key: retained[law]['models'][model][key]\n"
        "                    for key in ('pmf', 'mean', 'calls', 'cvar_loss95')}\n"
        "                    for model in MODELS} for law in LAWS}})")
    text=change(text,"        need(counts['completed_worlds'] == 64\n             and counts['law_states'] == prepared['G']['scientific_result']['law_states']",
        "        need(counts['G_frames_verified'] == 64\n"
        "             and counts['completed_worlds'] == counts['expected_worlds']\n"
        "             and [w['world'] for w in worlds] == prepared['shard']['world_indices']\n"
        "             and counts['law_states'] == counts['expected_law_states']")
    start=text.index('        statistics, pools = summarize(worlds, q)')
    end=text.index('    finally:\n        evidence.close_prefix()',start)
    replacement=(HERE/'V_RUN_FINAL_FRAGMENT.txt').read_text()
    text=text[:start]+replacement+text[end:]
    ast.parse(text)
    save(HERE/'source/verify_once.py',text.encode())
    for name,path in (('verification_scope.py',HERE/'verification_scope.py'),
        ('shard_contract.py',Path('/tmp/wsp601614-neuron-shards-v103/source/shard_contract.py'))):
        save(HERE/'source'/name,path.read_bytes())
    save(HERE/'diffs/verify_once.py.diff',''.join(difflib.unified_diff(raw.decode().splitlines(True),
        text.splitlines(True),fromfile='original/verify_once.py',tofile='V104/verify_once.py')).encode())
    print({'source_only':True,'Actor_DP_rng_calls':0,'V_source':pin(text.encode())})

if __name__=='__main__':finish(*begin())
