"""Generate independent030 signing contract while retaining original key handling."""
import ast,hashlib,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def successor_names(text):
    # Version tokens must never rewrite a coincidental substring of an input digest.
    return ''.join(token if re.fullmatch('[0-9a-f]{64}',token) else token.replace('029','030')
                   for token in re.split('([0-9a-f]{64})',text))
old=HERE.parent/'product029'
signer=(old/'sign_hcsn_candidate029.py').read_bytes();assert sha(signer)=='54daef6cc6dd2a7e912b22008f42554e3ece36a6a4e6ab5157e4c3b8dc05756a'
s=successor_names(signer.decode()).replace('FUNCTIONAL_FLIGHT_ASYNC_READ_SCOPE_FIX','FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD')
s=s.replace('flight-async-independent-verification','monitor-completion-independent-verification')
needle="'strict_abi_or_accessor_exemptions':0}"
assert s.count(needle)==1
s=s.replace(needle,"'strict_abi_or_accessor_exemptions':0,'unchanged_existing_methods':316,\n        'modified_existing_methods':5,'added_methods':3,'added_class_entries':1,\n        'old029_async_scope_preserved':True,'original_deadlines_and_watchdogs_preserved':True}")
original_ast=ast.parse(signer);new_ast=ast.parse(s)
for name in ('CERT','ENV_NAME','KEY_SHA','WEIGHT_SHA','PRIVATE','LOADER','SOURCE'):
    def assignment(tree):return next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets))
    assert ast.dump(assignment(original_ast))==ast.dump(assignment(new_ast)),name
dest=HERE/'sign_hcsn_candidate030.py';dest.write_text(s);signer_pin={'bytes':len(s.encode()),'sha256':sha(s.encode())}
prep=(old/'prepare_signing029.py').read_bytes();assert sha(prep)=='11d54af9817bbf972b7e8d7be396f2953b6948cd9c08d458d967de29c8b35cea'
p=successor_names(prep.decode()).replace('parent028','parent029').replace('release568766028-r1','release568766029-r1')
p=p.replace('product030-flight-async-r1','product030-monitor-completion-r1')
p=p.replace('FUNCTIONAL_FLIGHT_ASYNC_READ_SCOPE_FIX','FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD')
p=p.replace('functional-flight-async-build','functional-monitor-completion-build').replace('flight-async-independent-verification','monitor-completion-independent-verification')
p=p.replace("TASK/'source-r1/sign_hcsn_candidate030.py'","TASK/'source-signing-r1/sign_hcsn_candidate030.py'")
p=p.replace('54daef6cc6dd2a7e912b22008f42554e3ece36a6a4e6ab5157e4c3b8dc05756a',signer_pin['sha256'])
p=p.replace('len(raw)==13258','len(raw)=='+str(signer_pin['bytes']))
p=p.replace('a3455e34fd78ec27cc646d50301846d5be6668b7fcc475efe8a18cd0992d094b','9d936c7c117039d8afac5fe1053121e34f0154725de4452aea6b66ad76e0d7f8')
p=p.replace("v['modified_existing_methods']==7","v['modified_existing_methods']==5").replace("v['unchanged_existing_methods']==96","v['unchanged_existing_methods']==316")
needle="and v['unchanged_class_entries']==2825 and v['changed_class_entries']==3"
assert p.count(needle)==1
p=p.replace(needle,needle+"\n         and v['added_class_entries']==1 and v['new_class_method_count']==7\n         and v['old029_async_scope_preserved'] is True and v['original_deadlines_and_watchdogs_preserved'] is True")
ast.parse(p);(HERE/'prepare_signing030.py').write_text(p)
result={'schema':'hepta.030.signing-source-derivation.v1','parent_signer_sha256':sha(signer),'parent_preparer_sha256':sha(prep),
        'signer':signer_pin,'preparer':{'bytes':len(p.encode()),'sha256':sha(p.encode())},
        'credential_handling_and_once_intents_preserved':True,'phone_operations':0}
(HERE/'SIGNING-DERIVATION.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
