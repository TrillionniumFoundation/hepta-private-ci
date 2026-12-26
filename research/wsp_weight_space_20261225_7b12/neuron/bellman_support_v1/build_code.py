"""Prepare the two-stage source from the immutable active-support predecessor; no science."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'source'

def write(name,body):
    raw=body.encode() if isinstance(body,str) else body
    with (ROOT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.chmod(ROOT/name,0o600)

def change(body,old,new):
    if body.count(old)!=1:raise ValueError('PATCH_NOT_UNIQUE:'+old[:100])
    return body.replace(old,new)

def main():
    f=(OLD/'SOURCE_FREEZE.json').read_bytes()
    assert hashlib.sha256(f).hexdigest()=='f750382884872b80bea78183010b29fc46d833b6e4b1dabbb9c396ce1e564c4b'
    for row in json.loads(f)['files']:
        raw=(OLD/row['file']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
    old=(OLD/'driver.py').read_text();body=old
    pairs=[
      ('"""One predeclared support proposal and conditional exact pricing experiment."""',
       '"""True Bellman proposal at one saved price and at most one secant verification."""'),
      ('from fractions import Fraction as F\nimport json','from fractions import Fraction as F\nimport hashlib\nimport json'),
      ('import qualification\n','import qualification_initial as qualification\n'),
      ("result['pricing_DP_call_interval'] = [0, 0]\n",
       "result['pricing_DP_call_interval'] = [0, 0]\n    result['initial_pricing_DP_completed_exact'] = 0\n    result['initial_pricing_DP_call_interval'] = [0, 0]\n    result['verification_pricing_DP_completed_exact'] = 0\n    result['verification_pricing_DP_call_interval'] = [0, 0]\n"),
      ("'new_exact_pricing_DP_maximum': 1, 'new_LP': 0","'new_exact_pricing_DP_maximum': 2, 'new_LP': 0"),
      ("{'synthetic_groups': [0, 6], 'refusals': [0, 4]","{'synthetic_groups': [0, 7], 'refusals': [0, 4]"),
      ("len(qresult['analytic_groups']) == 6","len(qresult['analytic_groups']) == 7"),
      ("counts['analytic_groups_completed'], counts['synthetic_refusals_completed'] = 6, 4",
       "counts['analytic_groups_completed'], counts['synthetic_refusals_completed'] = 7, 4"),
      ("result['graph'] = graph.validate(data['nodes'], actual=True)",
       "result['graph'] = graph.validate(data['nodes'], actual=True)\n        joint_support = {(reward, n['tick']+1) for n in data['nodes'] for reward in (-n['fee'], 1-n['fee'], -1-n['fee'])}\n        graph.need(len(joint_support) <= 1188, 'JOINT_SUPPORT_STRUCTURAL_BOUND')\n        result['joint_support_bound'] = {'actual_union_size': len(joint_support), 'universal_node_bound': 1188,\n            'basis': 'Root tick0, every continuation raises tick by one, inclusive N equals terminal tick+1.'}"),
      ("            layout = evidence.pmf_parts(law, value)",
       "            graph.need(len(value) <= 1188 and set(value) <= joint_support, 'POLICY_TERMINAL_SUPPORT_BOUND')\n            layout = evidence.pmf_parts(law, value)"),
      ("                elif alias is not None:\n                    result['method_status'] = 'OLD_COMPLETE_POLICY_REUSED_NO_NEW_PRICING'\n",""),
      ("'FIXED_SINGLE_PRICE_COMPLETE'","'FIXED_TWO_STAGE_PRICE_COMPLETE'")
    ]
    for a,b in pairs:body=change(body,a,b)
    a=body.index("        reserve()\n        phase('ONE_SAVED_POTENTIAL_PROPOSAL'")
    b=body.index("        old = input_loader.old_law_pmfs",a)
    body=body[:a]+(ROOT/'INITIAL_FRAGMENT.txt').read_text()+body[b:]
    a=body.index("                    result['pricing_DP_completed_exact'] = None")
    b=body.index("                    common = graph.checked",a)
    body=body[:a]+(ROOT/'VERIFICATION_FRAGMENT.txt').read_text()+body[b:]
    ast.parse(body);write('bellman_driver.py',body)
    diff=''.join(difflib.unified_diff(old.splitlines(True),body.splitlines(True),fromfile='predecessor/driver.py',tofile='bellman_driver.py'))
    oldev=(OLD/'evidence_io.py').read_text();ev=oldev
    ev=change(ev,"FILES = (['PROPOSAL.policy', 'PRICE.policy', 'DECISIONS.private.bin']",
              "FILES = (['PROPOSAL.policy', 'PRICE.policy', 'INITIAL.policy', 'DECISIONS.private.bin']")
    ev=change(ev,"+ ['VALUES_PART%d.private.bin' % i for i in range(VALUE_PARTS)]",
              "+ ['VALUES_PART%d.private.bin' % i for i in range(VALUE_PARTS)]\n         + ['INITIAL_VALUES_PART%d.private.bin' % i for i in range(VALUE_PARTS)]")
    ev=change(ev,"'hepta-active-support-result-v1'","'hepta-bellman-support-result-v1'")
    ev=change(ev,"    def value_parts(self, values):","    def value_parts(self, values, prefix='VALUES'):")
    ev=change(ev,"        need(len(values) == 396, 'VALUE_COUNT')",
              "        need(len(values) == 396 and prefix in ('VALUES', 'INITIAL_VALUES'), 'VALUE_COUNT_PREFIX')")
    ev=change(ev,"self.store('VALUES_PART%d.private.bin' % i, body, raw=True)",
              "self.store('%s_PART%d.private.bin' % (prefix, i), body, raw=True)")
    ast.parse(ev);write('evidence_io.py',ev)
    diff+=''.join(difflib.unified_diff(oldev.splitlines(True),ev.splitlines(True),fromfile='predecessor/evidence_io.py',tofile='evidence_io.py'))
    write('EXACT_CODE_DIFF.txt',diff)
    files=[]
    for n in ('bellman_driver.py','evidence_io.py','EXACT_CODE_DIFF.txt'):
        raw=(ROOT/n).read_bytes();files.append({'file':n,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    write('CODE_BUILD_RECEIPT.json',json.dumps({'files':files,'new_scientific_operations':0},sort_keys=True,indent=2)+'\n')
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print(json.dumps({'files':files,'new_scientific_operations':0}),flush=True)

if __name__=='__main__':main()
