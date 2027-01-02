"""Persist every native forward before announcing its completion."""
import json
import math
from pathlib import Path
import numpy as np
from fixed_cell import sha


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n')


def endpoint_metrics(parent, candidate, label):
    p, q = parent.astype(np.float64), candidate.astype(np.float64)
    pm, qm = float(np.max(p)), float(np.max(q))
    lp = pm+math.log(math.fsum(math.exp(float(v)-pm) for v in p))
    lq = qm+math.log(math.fsum(math.exp(float(v)-qm) for v in q))
    competitor = max(float(np.max(q[:label],initial=-math.inf)),float(np.max(q[label+1:],initial=-math.inf)))
    return {'parent_requested_token_nll':lp-float(p[label]),'candidate_requested_token_nll':lq-float(q[label]),
        'candidate_requested_token_margin':float(q[label])-competitor,
        'kl_parent_candidate':math.fsum(math.exp(float(a)-lp)*(float(a)-lp-float(b)+lq) for a,b in zip(p,q)),
        'max_abs_logit_change':float(np.max(np.abs(q-p)))}


class Recorder:
    def __init__(self, output, report, solution, old_hidden, native):
        self.output, self.report, self.solution, self.old_hidden, self.native = output,report,solution,old_hidden,native

    def __call__(self, phase, step, prefix, prefix_matches, observation):
        directory = self.output/phase
        files = {}
        for suffix,array in (('prefix',prefix),('hidden',observation['hidden']),
                             ('parent_logits',observation['parent']),('candidate_logits',observation['candidate'])):
            path = directory/('%02d_%s.npy' % (step,suffix))
            np.save(path,array,allow_pickle=False)
            files[suffix] = {'file':str(path.relative_to(self.output)),'sha256':sha(path),'bytes':path.stat().st_size}
        hidden, comparison = observation['hidden'], None
        if prefix_matches:
            difference = hidden.astype(np.float64)-self.old_hidden[step].astype(np.float64)
            comparison = {'bitwise_equal':bool(np.array_equal(hidden,self.old_hidden[step])),
                          'max_abs':float(np.max(np.abs(difference))),'l2':float(np.linalg.norm(difference))}
        row = {'step':step,'prefix_tokens':prefix.tolist(),'prefix_matches_requested_path':prefix_matches,
               'chosen_token':observation['chosen_token'],'parent_token':observation['parent_choice'],
               'requested_token':int(self.solution[step]),'old_capture_comparison':comparison,'files':files,
               'residual_cost':observation['residual_cost'],'addition_wall_seconds':observation['addition_wall_seconds'],
               **endpoint_metrics(observation['parent'],observation['candidate'],int(self.solution[step]))}
        self.report['phases'][phase]['rows'].append(row)
        self.report['completed_rows'] += 1
        self.native._event('native_forward_completed',**observation['receipt'])
        self.native._event('external_fixed_cell_completed',phase=phase,row=step,
                           chosen_token=observation['chosen_token'],candidate_logits_sha256=files['candidate_logits']['sha256'])
        write_json(self.output/'checkpoint.json',self.report)
