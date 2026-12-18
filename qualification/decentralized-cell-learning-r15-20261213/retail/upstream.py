"""Read only pinned public simulator data. Execute a small inspected subset of the toolkit."""
import ast
import hashlib
import json
from collections import Counter
from pathlib import Path
import subprocess
import types

from pydantic import BaseModel

HERE=Path(__file__).resolve().parent
PIN='d92229001ad574251e4696545abcae1e74c3edaf'
OLD=HERE.parents[1]/'decentralized-cell-learning-r13-20261212'/'organic'
PINS={
  'src/tau2/domains/retail/tools.py':'d0a9afdd44dbb1e7b1b4d19e0acf8ba9e3c99db78f775383a4b63fe5b0ccf52a',
  'src/tau2/domains/retail/data_model.py':'f5ad09590953855cc49d2ab2ad5c0594be408cae74d1500fb278e5a6bf2c50d6',
  'data/tau2/domains/retail/db.json':'413a65160adbdb5fde0ffc0015c49b6d70250b10c18128de169b597af7766765',
  'data/tau2/domains/retail/tasks.json':'8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8',
}
NAME='cancel_pending_order'
REASONS=['no longer needed','ordered by mistake']
SOURCES='cfmo'

def read(repo,path,expected=None):
    data=subprocess.check_output(['git','-C',repo,'show',PIN+':'+path])
    if hashlib.sha256(data).hexdigest()!=(expected or PINS[path]):
        raise ValueError('upstream version mismatch')
    return data

def toolkit(repo):
    model,tools='src/tau2/domains/retail/data_model.py','src/tau2/domains/retail/tools.py'
    mod=types.ModuleType('projection')
    ns=vars(mod)
    ns['DB']=BaseModel
    tree=ast.parse(read(repo,model))
    tree.body=[s for s in tree.body if isinstance(s,(ast.ClassDef,ast.Assign)) or
               isinstance(s,ast.ImportFrom) and s.module in ('pydantic','typing')]
    exec(compile(tree,model,'exec'),ns)
    orig=ast.parse(read(repo,tools))
    cls=next(x for x in orig.body if isinstance(x,ast.ClassDef) and x.name=='RetailTools')
    cls.bases=[]
    only={'_get_user','_get_order','_get_payment_method',NAME}
    cls.body=[s for s in cls.body if isinstance(s,ast.FunctionDef) and s.name in only]
    assert {s.name for s in cls.body}==only
    for method in cls.body:
        method.decorator_list=[]
    orig.body=[cls]
    exec(compile(orig,tools,'exec'),ns)
    db=ns['RetailDB'].model_validate_json(read(repo,'data/tau2/domains/retail/db.json'))
    tasks=json.loads(read(repo,'data/tau2/domains/retail/tasks.json'))
    return db,tasks,ns['RetailTools']

def writes(task):
    return [(a['arguments']['order_id'],a['arguments']['reason']) for a in
            task['evaluation_criteria']['actions'] if a['name']==NAME]

def owner(db,task):
    # Evaluator resolves the simulated account. The policy sees pending orders only.
    keys=set()
    for act in task['evaluation_criteria']['actions']:
        args=act['arguments']
        if args.get('order_id') in db.orders:
            keys.add(db.orders[args['order_id']].user_id)
        if 'user_id' in args:
            keys.add(args['user_id'])
    assert len(keys)<=1 and keys<=set(db.users)
    return next(iter(keys),None)

def logs(repo,tasks):
    archive=json.loads((OLD/'archive.json').read_text())['archives']
    traces={}
    metadata={}
    for src in SOURCES:
        info=archive['retail_'+src]
        content=json.loads(read(repo,info['path'],info['sha256']))
        upstream={x['id']:x for x in content['tasks']}
        rows=Counter()
        metrics=Counter()
        for task in tasks:
            t=task['id']
            metrics['same_target']+=sorted(writes(task))==sorted(writes(upstream[t]))
            metrics['same_scenario']+=task['user_scenario']==upstream[t]['user_scenario']
        for trial in content['simulations']:
            key=trial['task_id']
            rows[key]+=1
            seq=[]
            for msg in trial['messages']:
                if msg['role']!='assistant':
                    continue
                for call in msg.get('tool_calls') or ():
                    if call['name']==NAME:
                        a=call['arguments']
                        seq.append((a.get('order_id'),a.get('reason')))
            traces.setdefault((key,src),[]).append((trial['reward_info']['reward'],seq))
            metrics['trials']+=1
            metrics['calls']+=len(seq)
        assert set(rows.values())=={4} and len(rows)==len(tasks)
        metadata[src]=metrics
    return traces,metadata

if __name__=='__main__':
    import sys
    db,tasks,Tool=toolkit(sys.argv[1])
    print(len(db.orders),len(tasks))
    print(len({owner(db,x) for x in tasks}))
    traces,meta=logs(sys.argv[1],tasks)
    print(meta)
