"""One body replay, two actual actor endpoints, full per-input exact-law validation."""
import traceback
import numpy as np
from model_bridge import need,raw,same,finite,edit,body,actors,drift,identity
from cache_io import baseline_check,write_arrays,write_json
from law_validation import evaluate_input
from path_law import NAMES,SHAPES


def replay(model,data,start,cache,values,proposal_exp,alpha,beta,c,original,
           output,work,journal,metrics,valid,comparison_rows):
    arrays={'ids':data['id'][start:start+32]};complete=False;failure=None;restored=False
    try:
        edit(model,alpha,beta,0.0)
        tree=body(model,data['x'][start:start+32],work)
        with work.phase('terminal_reward_replay'):
            quality=model.flat_rewards(tree,data['target'][start:start+32],data['label'][start:start+32])
            reward=quality-5e-6*model.costs;finite(quality,'quality');finite(reward,'reward')
        logits0,p0=actors(model,tree,work)
        baseline_check(tree,quality,reward,logits0,p0,cache)
        journal.append(dict(event='baseline_all_bits_equal',start=start,rows=32))
        edit(model,alpha,beta,c);logits1,p1=actors(model,tree,work)
        changed=identity(model)
        need({k:v for k,v in changed.items() if k not in ('parameter::alpha','parameter::beta')}
             =={k:v for k,v in original.items() if k not in ('parameter::alpha','parameter::beta')},'only_actor_changed')
        if start==0:
            write_arrays(output/'PROPOSED_STANDARD_ACTOR.npz',dict(standard_weight=model.alpha,
                standard_bias=model.beta,mean=model.mean,scale=model.scale))
            write_json(output/'WEIGHT_EDIT.json',dict(c=c,c_hex=c.hex(),
                alpha_old_hex=float(alpha[90,2]).hex(),alpha_new_hex=float(model.alpha[90,2]).hex(),
                beta_old_hex=float(beta[2]).hex(),beta_new_hex=float(model.beta[2]).hex(),
                identity_before=original,identity_edited=changed,
                deployment=False,acceptance_pending=True,old_c_accept_unchanged=True))
        journal.append(dict(event='actual_actor_edit',start=start,c=c,
                            drift=drift(logits1,p1,(logits0,p0),c)))
        for name in ('p0','pt','pit'):
            arrays['physical_'+name+'_probability']=tree[name].detach().numpy().copy()
        for arm,ls,ps in (('baseline',logits0,p0),('edited',logits1,p1)):
            for k in range(3):
                arrays[arm+'_actor_'+str(k)+'_probability']=ps[k].detach().numpy().copy()
                arrays[arm+'_actor_'+str(k)+'_logits']=ls[k].detach().numpy().copy()
        arrays['quality']=quality;arrays['reward']=reward
        for name,shape in zip(NAMES,SHAPES):
            arrays[name+'_counts']=np.full((32,)+shape,-1,dtype=np.int64)
            arrays[name+'_cache_hit']=np.zeros((32,)+shape[:-1],dtype=np.bool_)
            arrays[name+'_cache_index']=np.full((32,)+shape[:-1],-1,dtype=np.int64)
        for row in range(32):
            def observe(name,position,node,hit):
                width=SHAPES[NAMES.index(name)][-1]
                arrays[name+'_counts'].reshape(32,-1,width)[row,position]=node.counts
                arrays[name+'_cache_hit'].reshape(32,-1)[row,position]=hit
                arrays[name+'_cache_index'].reshape(32,-1)[row,position]=node.cache_index
            def save_pstar(record):
                metrics[:,0,start+row]=record['Pstar_F64'];valid[:,0,start+row]=True
                journal.append(dict(event='Pstar_saved_before_qplus',start=start,row=row,
                                     id=int(data['id'][start+row]),**record))
            result,summary=evaluate_input(arrays,row,values[start+row],cache['quality'][row],
                model.costs.numpy(),proposal_exp,work,observe,save_pstar)
            metrics[:,1,start+row]=result['qplus_F64'];valid[:,1,start+row]=True
            comparison_rows.append(summary)
            journal.append(dict(event='input_complete',start=start,row=row,id=int(data['id'][start+row]),**result))
            work.count('metric_rows',4)
        complete=True
    except BaseException as error:
        failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc(),
                     active_q_node=work.q_active_node)
        raise
    finally:
        restore_error=None
        try:
            edit(model,alpha,beta,0.0);need(identity(model)==original,'batch_original_not_restored');restored=True
        except BaseException as error:
            restore_error=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        arrays['valid']=valid[:,:,start:start+32].copy()
        with work.phase('batch_arrays_export'):
            write_arrays(output/('BATCH_'+str(start).zfill(3)+('' if complete else '_PARTIAL')+'.npz'),arrays)
        write_json(output/('BATCH_'+str(start).zfill(3)+'_STATE.json'),dict(complete=complete,
            baseline_and_proposal_rows=32,original_restored=restored,restore_error=restore_error,failure=failure))
        if not restored:raise RuntimeError('batch_restore_failed')
