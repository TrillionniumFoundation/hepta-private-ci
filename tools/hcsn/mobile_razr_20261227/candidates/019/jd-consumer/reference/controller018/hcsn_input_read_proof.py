"""Original final-input evidence domain; no action type implies its scope."""
from hcsn_receipt_common import *

def validate_prepared_input(original_api,receipt,source,fresh,binding,nodes,force_whole=False):
    last=receipt.get('final_input_read');need(type(last) is dict,'ORIGINAL_FINAL_READ_RECORD')
    whole=last.get('complete_graph_equality_required');need(type(whole) is bool,'ORIGINAL_FINAL_READ_DOMAIN')
    need(not force_whole or whole,'ORIGINAL_ROLE_REQUIRES_WHOLE_GRAPH')
    mode='unchanged_complete_graph' if whole else 'same_live_ax_identity_and_subtree'
    need(last.get('target_continuity')==mode and receipt.get('target_continuity')==mode,
      'ORIGINAL_PREPARATION_AND_FINAL_READ_AGREE')
    original_api.final_input(receipt,fresh,binding,whole)
    if whole:
        need(source['graph_sha256']==fresh['graph_sha256'],'UNCHANGED_ORIGINAL_WHOLE_SOURCE')
        return {'domain':'whole_graph','source_prepared_complete_graph_equal':True}
    old=nodes(source);new=nodes(fresh)
    a=old.get(receipt.get('proposed_node_id'));z=new.get(receipt.get('node_id'))
    need(a is not None and z is not None and a['path']==z['path']==receipt.get('node_path'),'ORIGINAL_LIVE_TARGET_PATH')
    def subtree(rows,root):
        result={}
        for n in rows.values():
            if n['path']==root['path'] or n['path'].startswith(root['path']+'/'):
                relative=n['path'][len(root['path']):]
                result[relative]={k:v for k,v in n.items() if k not in ('id','parent','path')}
        return result
    need(same(subtree(old,a),subtree(new,z)),'UNCHANGED_SOURCE_PREPARED_TARGET_SUBTREE')
    return {'domain':'live_target_subtree','source_prepared_target_subtree_equal':True}
