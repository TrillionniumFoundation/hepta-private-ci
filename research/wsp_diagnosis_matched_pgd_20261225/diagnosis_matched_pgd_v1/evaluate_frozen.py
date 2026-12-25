"""Original F32 full-model execution and two-slot selection; no fitting."""
import ast
import math
import time

import numpy as np
import torch

from execution_io import dump, save_array, sha
from prepare_case import identity
from validation_contract import select, paired_changes


def network_class(source):
    tree=ast.parse(source.read_text())
    nodes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='MLP32']
    assert len(nodes)==1
    namespace={'nn':torch.nn}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source),'exec'),namespace)
    return namespace['MLP32']


def evaluate(state, weights, images, labels, MLP32, folder, split):
    assert torch.get_num_threads()==1
    source_identity=identity(state)
    x=torch.from_numpy(np.array(images,copy=True)).float().unsqueeze(1).div_(255)
    y=np.asarray(labels,dtype=np.int64)
    W=state['classifier.weight'].numpy()
    cache={};metrics={};predictions={};physical_calls=0
    for name,array in [('source',W)]+list(weights.items()):
        key=sha(array.tobytes())
        if key not in cache:
            start=time.process_time();wall=time.perf_counter()
            model=MLP32().cpu().eval()
            copy={k:v.detach().clone() for k,v in state.items()}
            copy['classifier.weight']=torch.from_numpy(array.copy())
            model.load_state_dict(copy,strict=True)
            for k,v in state.items():
                if k!='classifier.weight':
                    assert model.state_dict()[k].numpy().tobytes()==v.numpy().tobytes()
            with torch.no_grad():
                logits=torch.cat([model(batch) for batch in x.split(256)])
            pred=logits.argmax(1).numpy().copy()
            matrix=np.zeros((10,10),dtype=np.int64)
            np.add.at(matrix,(y,pred),1)
            physical_calls+=math.ceil(len(y)/256)
            cache[key]={'pred':pred,'confusion':matrix.tolist(),
                        'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall,
                        'forward_calls':math.ceil(len(y)/256),'first_owner':name}
        value=cache[key];predictions[name]=value['pred']
        matrix=value['confusion'];recalls=[row[c]/sum(row) for c,row in enumerate(matrix)]
        metrics[name]={'weight_SHA256':key,'confusion':matrix,'BA':sum(recalls)/10,'recall':recalls,
                       'cached_from':value['first_owner'],'physical_cost':{k:value[k] for k in ['CPU_seconds','wall_seconds','forward_calls']}
                        if name==value['first_owner'] else {'CPU_seconds':0.,'wall_seconds':0.,'forward_calls':0}}
        if name!='source':
            metrics[name]['paired']=paired_changes(predictions['source'],value['pred'],y)
        assert identity(state)==source_identity
    path=folder/(split+'_predictions.npz')
    pin=save_array(path,labels=y,**predictions)
    result={'split':split,'examples':len(y),'metrics':metrics,'distinct_serialized_states':len(cache),
            'physical_full_model_forward_calls':physical_calls,'original_full_model':True,
            'predictions_file':path.name,'predictions_SHA256':pin,'source_unchanged':True,
            'test_is_previously_exposed_repeat':split=='exposed_test_repeat'}
    dump(folder/(split+'_evaluation.json'),result)
    return result


def choose(fit, validation):
    choices={}
    source=validation['metrics']['source']['confusion']
    for name in ['full_direct','full_Adam','row_direct','row_Adam']:
        domain=name.split('_',1)[0]
        result=select(source,validation['metrics'][name]['confusion'],fit['pairs'][domain]['qualified'])
        result['selected_state']='source' if result['selected']=='source' else name
        result['selected_weight_SHA256']=validation['metrics'][result['selected_state']]['weight_SHA256']
        choices[name]=result
    return choices
