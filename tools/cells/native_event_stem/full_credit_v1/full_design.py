"""Deterministic data and differences, frozen without evaluating the model."""
import argparse,hashlib,json,math
from pathlib import Path
from full_contract import *

def primary_cases():
    answer=[]
    for label,n,resets in [('mixed_1',1,()),('mixed_4',4,()),('mixed_16_reset',16,(8,)),
        ('mixed_16_no_reset',16,()),('zero_4',4,()),('low_energy_16',16,()),
        ('first_reset_4',4,(0,)),('every_reset_4',4,(0,1,2,3))]:
        rows=[]
        for t in range(n):
            features=[quantize(.7*math.sin((t+1)*(j+3)*.37)+.15*math.sin((j+1)*.91)) for j in range(INPUT)]
            if label=='zero_4':features=[0]*INPUT
            if label=='low_energy_16':features=[(Q//(1<<24))*(1 if (j+t)%2 else -1) for j in range(INPUT)]
            rows.append([int(t in resets),features])
        targets=[[quantize(.6*math.sin(.31*(h+1)+.19*(t+1))) for h in range(HEADS)] for t in range(n)]
        answer.append({'name':label,'rows':rows,'targets':targets,'state':[Q//2]*STATE_WORDS})
    return answer

def bit_record(bits):
    packed=bytearray((len(bits)+7)//8)
    for i,value in enumerate(bits):
        if value:packed[i//8]|=1<<(i%8)
    return packed.hex()

def parameter_directions(scope='all'):
    blocks=parameter_blocks();coordinates=[];directions=[]
    for b,(name,spec) in enumerate(blocks.items()):
        if scope=='heads' and not name.startswith('head.'):continue
        m,start=spec['words'],spec['start']
        points=(0,m-1) if name.endswith('.bias') else (0,m//2,m-1)
        for k in points:coordinates.append({'kind':'parameter_coordinate','block':name,'parameter_index':start+k})
        bits=[(17*j+13*b+5)%19<9 for j in range(m)]
        directions.append({'kind':'parameter_direction','block':name,'start':start,'count':m,
          'positive_bits_little_endian_hex':bit_record(bits),'normalization':math.sqrt(m)})
    begin=layout()['head.PERC'][0]-PARAM_START if scope=='heads' else 0
    count=PARAMETERS-begin
    global_directions=[]
    for k in range(8):
        bits=[(j*(2*k+3)+11*k+7)%101<50 for j in range(count)]
        global_directions.append({'kind':'parameter_direction','block':'all_'+scope,'number':k,
            'start':begin,'count':count,'positive_bits_little_endian_hex':bit_record(bits),
            'normalization':math.sqrt(count)})
    return coordinates,directions,global_directions

def state_feature_coordinates():
    return ([{'kind':'state_coordinate','index':i} for i in (0,17,63,64,127,128,191,255)]+
       [{'kind':'feature_coordinate','event':t,'index':j} for t,j in ((0,0),(0,31),(3,7),(7,19),(8,0),(8,31),(15,11),(15,31))])

def design(scope='all'):
    coordinates,blocks,dense=parameter_directions(scope)
    ordinary=coordinates+blocks+dense+(state_feature_coordinates() if scope=='all' else [])
    return {'schema':'hepta.full-credit.preregistered-design.v1','scope':scope,
        'primary_cases':primary_cases(),'ordinary_episodes':['mixed_16_reset','mixed_16_no_reset'],
        'ordinary_directions':ordinary,'ordinary_steps':FD_ORDINARY_STEPS,
        'low_rms_episode':'zero_4','low_rms_directions':blocks,'low_rms_steps':FD_LOW_RMS_STEPS,
        'expected_fd_comparisons':len(ordinary)*3*2+len(blocks)*3,
        'first_reset_replay_state':[Q//4 if i%2 else 3*Q//4 for i in range(STATE_WORDS)]}

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    files={'FULL_DESIGN.json':design(),'HEAD_SLICE_DESIGN.json':design('heads'),'PARAMETER_LAYOUT.json':parameter_blocks()}
    manifest={}
    for name,value in files.items():
        raw=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
        (args.output/name).write_bytes(raw);manifest[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    (args.output/'DESIGN_MANIFEST.json').write_text(json.dumps({'science_evaluated':False,'files':manifest},indent=2,sort_keys=True)+'\n')
    print(json.dumps({'files':manifest,'full_fd':files['FULL_DESIGN.json']['expected_fd_comparisons'],
        'head_fd':files['HEAD_SLICE_DESIGN.json']['expected_fd_comparisons'],'science_evaluated':False}))
if __name__=='__main__':main()
