"""Target-free smooth probe, deliberately not a quality/lower-bound claim."""
from fractions import Fraction as F
import hashlib,json
import numpy as np
import modal_actuators as actuator
from natural400_common import owned,stable_tanh_derivative
import h2_contract as C

DEFINITION={'schema':'ndu.H2.target-free-probe.v1','text':'mean tanh(logit33) on fixed four editable positions',
    'numeric':'mean current output on the original actuator selected positions for I/A/V',
    'formula':'1/2+(text+image+audio+video)/16','range':['1/4','3/4'],
    'targets':False,'hard_quality':False,'hard_lower_bound':False,'trained':False}
IDENTITY=hashlib.sha256(json.dumps(DEFINITION,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()

class Probe:
    def __init__(self,packets):
        if type(packets) is not tuple or len(packets)!=2:raise ValueError('Original N2 packets')
        self.packets=packets
        self.positions=tuple(tuple(actuator.selected_positions(p,m,0) for m in C.MODES) for p in packets)
        if any(len(row[0])!=4 or any(not x for x in row) for row in self.positions):
            raise ValueError('Fixed nonempty four-modal probe support')
    def __call__(self,row,path,node):
        if type(row) is not int or row not in (0,1) or node['path']!=path:
            raise ValueError('Actual current-node probe')
        if node['packet_identity']!=self.packets[row].identity:raise ValueError('Same public context')
        outputs=node['raw']['outputs'];bars=[np.zeros(shape,dtype='<f8') for shape in C.SHAPES]
        ids=self.positions[row];text=np.asarray([outputs[0][j,33] for j in ids[0]],dtype='<f8')
        terms=[float(np.mean(np.tanh(text)))]
        for j,off in enumerate(ids[0]):bars[0][off,33]=stable_tanh_derivative(text)[j]/(16*len(ids[0]))
        for mode in (1,2,3):
            terms.append(float(np.mean(outputs[mode][list(ids[mode])])))
            bars[mode][list(ids[mode])]=1.0/(16*len(ids[mode]))
        value=float(.5+sum(terms)/16)
        return {'kind':'declared_smooth_terminal','output_identity':node['raw']['identity'],
            'terminal_definition_identity':IDENTITY,'value':F.from_float(value),
            'output_gradient':tuple(owned(x) for x in bars),'terms':tuple(terms),
            'selected_positions':ids,'definition':DEFINITION,'hard_gradient':False,
            'new_target_reads':0,'semantic_quality_or_lower_bound_claimed':False}
