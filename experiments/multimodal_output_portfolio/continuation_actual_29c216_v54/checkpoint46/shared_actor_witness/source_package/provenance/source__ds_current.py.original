"""Current physical state and persistent raw/output; no root-only alias."""
import numpy as np
import qvi_batch as q
import gain_parent
import gain_contract
import gc_contract as G
from natural400_common import seal
import ds_contract as C


def same_state(a,b,label):
    for name,shape in zip(C.STATE_NAMES,C.STATE_SHAPES):
        G.same(getattr(a,name),getattr(b,name),label+'.'+name)
        C.need(getattr(a,name).shape == shape, 'Full400 shape')


def qstate(parent):
    return q.State(*(np.array(getattr(parent['state'],name),dtype='<f8',order='C',copy=True)
                     for name in C.STATE_NAMES))


def parent(base,owner,packet,physical,cache,raws,outputs,origin,history,kind):
    same_state(physical,cache.readout_tape.state,'Physical/cache equality')
    value = {'profile':gain_contract.PROFILE,'base_identity':base.identity,
             'packet_identity':packet.identity,'origin_owner_identity':owner.identity,
             'origin_node_identity':origin,'origin_path':history,'kind':kind,
             'state':cache.readout_tape.state,'composed':cache,
             'raws':raws,'outputs':outputs}
    value['identity']=gain_parent.identity(value)
    return gain_parent.validate(base,packet,value)


def identity(node):
    p=node['parent']
    meta=(C.PROFILE,node['endpoint'],node['row'],node['W_sha256'],node['key'],
          node['origin_root_identity'],node['origin_parent_identity'],node['predecessor'],
          node['history'],node['remaining_flows'],node['remaining_resets'],node['cash'],
          node['entry_paid'],node['physical_ticks'],node['last_transition'],p['identity'])
    arrays=tuple((name,getattr(node['physical'],name)) for name in C.STATE_NAMES)
    arrays+=tuple(('raw%d'%m,a) for m,a in enumerate(p['raws']))
    arrays+=tuple(('output%d'%m,a) for m,a in enumerate(p['outputs']))
    return seal(C.PROFILE+':node:'+repr(meta),arrays)


def validate(base,owner,packet,node,root):
    C.need(node['endpoint'] in C.ENDPOINTS and node['row'] in (0,1), 'Endpoint/row')
    C.need(type(node['remaining_flows']) is int and 0<=node['remaining_flows']<=2,
           'Actual remaining flow horizon')
    C.need(type(node['remaining_resets']) is int and node['remaining_resets'] in (0,1),
           'Actual remaining reset count')
    C.need(type(node['entry_paid']) is bool, 'Entry fee state')
    C.need(node['origin_root_identity']==root.identity, 'Same endpoint origin root')
    C.need(node['physical_ticks']==16*(2-node['remaining_flows']), 'Consumed physical ticks')
    node['physical'].validate()
    gain_parent.validate(base,packet,node['parent'])
    same_state(node['physical'],node['parent']['state'],'Full actual current parent')
    C.need(node['parent']['origin_owner_identity']==owner.identity,
           'Current raw/output and original fixed owner')
    C.need(node['identity']==identity(node), 'Complete current state, path and cash identity')
    return node


def make(*,endpoint,row,W_sha256,key,origin_root,origin_parent,predecessor,history,
         remaining_flows,remaining_resets,cash,entry_paid,physical,parent,last_transition):
    value={'schema':'ndu.dynamic-share.current-parent.v1','endpoint':endpoint,'row':row,
           'W_sha256':W_sha256,'key':key,'origin_root_identity':origin_root.identity,
           'origin_parent_identity':origin_parent['identity'],'predecessor':predecessor,
           'history':history,'remaining_flows':remaining_flows,'remaining_resets':remaining_resets,
           'cash':cash,'entry_paid':entry_paid,'physical_ticks':16*(2-remaining_flows),
           'last_transition':last_transition,'physical':physical,'parent':parent}
    value['identity']=identity(value)
    return value


def summary(node):
    """Small index; full node itself has a separate durable typed record."""
    return {k:node[k] for k in ('endpoint','row','W_sha256','key','identity',
        'origin_root_identity','origin_parent_identity','predecessor','history',
        'remaining_flows','remaining_resets','cash','entry_paid','physical_ticks','last_transition')}
