"""Full NPZ/NPY word admission and stored parameter/cotangent joins only."""
from pathlib import PurePosixPath
import ast
import io
import struct
import zipfile
import numpy as np
from reader_io import require, pin, exact, decode
from saved_tools import saved_array, public, same

NAMES=('T_weight','T_bias','I_weight','I_bias','A_weight','A_bias','V_weight','V_bias',
       'modal_drive','critic_weight','critic_bias')
NPZ_SHA='558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7'

def npy(raw):
    require(type(raw) is bytes and len(raw)<=8<<20 and raw[:6]==b'\x93NUMPY','bounded original NPY')
    version=tuple(raw[6:8]);require(version in ((1,0),(2,0),(3,0)),'documented NPY format')
    width=2 if version==(1,0) else 4
    length=int.from_bytes(raw[8:8+width],'little');start=8+width
    require(0<length<=65536 and start+length<=len(raw),'bounded complete NPY header')
    header=raw[start:start+length];require(header.endswith(b'\n'),'complete NPY header LF')
    obj=ast.literal_eval(header.decode('utf8' if version==(3,0) else 'latin1').strip())
    require(type(obj) is dict and set(obj)=={'descr','fortran_order','shape'} and obj['descr']=='<f8'
            and type(obj['fortran_order']) is bool and type(obj['shape']) is tuple and len(obj['shape'])<=64,
            'original unstructured binary64 NPY schema')
    count=1
    for dimension in obj['shape']:
        require(type(dimension) is int and dimension>=0,'NPY shape integer')
        count*=dimension;require(count*8<=8<<20,'NPY words ceiling')
    body=raw[start+length:];require(len(body)==count*8,'NPY full payload EOF without trailing bytes')
    value=np.frombuffer(body,dtype='<f8').reshape(obj['shape'],order='F' if obj['fortran_order'] else 'C')
    descriptor=saved_array(value)
    return value,{'npy':pin(raw),'array':descriptor,'fortran_order':obj['fortran_order']}

def npz(raw,expected_names,total):
    require(type(raw) is bytes and len(raw)<=8<<20 and type(total) is int and 0<total<=100,'bounded complete NPZ')
    # Exact standard EOCD with no comment/trailing bytes for original np.savez.
    require(len(raw)>=22 and raw[-22:-18]==b'PK\x05\x06' and raw[-2:]==b'\0\0','original NPZ exact EOF')
    arrays={};inventory={};expanded=0
    with zipfile.ZipFile(io.BytesIO(raw),'r') as z:
        infos=z.infolist();require(len(infos)==total,'complete original NPZ member count')
        for info in infos:
            name=info.filename
            require(name not in inventory and not info.is_dir() and '/' not in name and '\\' not in name
                    and name.endswith('.npy') and not info.flag_bits&1 and info.file_size<=8<<20,'plain unique NPZ members')
            member=z.read(info);expanded+=len(member);require(expanded<=16<<20,'NPZ expanded ceiling')
            require(len(member)==info.file_size,'complete NPZ member EOF/CRC')
            inventory[name]=pin(member)
            stem=name[:-4]
            if stem in expected_names:arrays[stem]=npy(member)[0]
    require(set(arrays)==set(expected_names),'all declared saved arrays present')
    return arrays,{'archive':pin(raw),'members':inventory,'arrays':{k:saved_array(v) for k,v in arrays.items()}}

def verify_arrays(arm,control_source,observe):
    archive=arm.evidence.archive
    metadata=decode(control_source.member('frozen_source/metadata/JOINT_CHECKPOINT_METADATA.json',32<<20))
    require(len(metadata['arrays'])==58 and metadata['sha256']==NPZ_SHA and metadata['bytes']==7039982,
            'fixed complete58-array B2 BEFORE archive identity')
    raw=arm.selected('saved_checkpoint.original_npz_read:return')
    require(exact(pin(raw),{k:metadata[k] for k in ('bytes','sha256')}),'original saved checkpoint full raw bytes')
    original,npz_report=npz(raw,tuple(metadata['arrays']),58)
    require(len(arm.array_returns)==58,'58 individual actual constructor-array returns')
    for (name,wanted),saved in zip(metadata['arrays'].items(),arm.array_returns):
        value=saved['value'];descriptor=saved_array(value)
        require(same(value,original[name]) and descriptor['dtype']==wanted['dtype']
                and descriptor['shape']==wanted['shape']
                and exact({k:descriptor[k] for k in ('bytes','sha256')},wanted['raw_words']),
                'each actual58-array return is exactly the original NPZ words')
        observe({'kind':'original58_array_join','name':name,'entry':saved['entry'],'words':descriptor})
    admitted=arm.selected('complete_saved_shared_checkpoint_admission',path=('metadata',))
    require(exact(public(admitted),metadata),'typed checkpoint admission uses same complete fixed metadata')
    require(arm.selected('complete_saved_shared_checkpoint_admission',path=('selected_phase',))=='shared'
            and arm.selected('complete_saved_shared_checkpoint_admission',path=('actual_all_58_word_arrays',)) is True
            and arm.selected('complete_saved_shared_checkpoint_admission',path=('new_initialization',)) is False,
            'actual shared BEFORE selection, no reinitialization')
    parent_arrays=tuple(name[6:] for name in metadata['arrays'] if name.startswith('base__'))
    require(len(parent_arrays)==23,'all original23 base blocks')
    base_raw=arm.selected('mm4.input.original_owner_file:return')
    base,base_report=npz(base_raw,parent_arrays,23)
    for name,value in base.items():require(same(value,original['base__'+name]),'same old23 original words '+name)
    kernel_raw=arm.selected('mm4.input.original_kernel_file:return')
    kernel,kernel_report=npz(kernel_raw,('kernel_weight','kernel_bias'),63)
    require(same(kernel['kernel_weight'],original['kernel__weight'])
            and same(kernel['kernel_bias'],original['kernel__bias']),'same complete original kernel words')
    files={};pins={}
    for stem in ('NEW11_BEFORE','NEW11_AFTER','GRADIENTS_NEW11','DIRECTIONS_NEW11'):
        file_raw=archive.member(stem+'.npz',2<<20);arrays,report=npz(file_raw,NAMES,11)
        files[stem]=arrays;pins[stem]=report
        observe({'kind':'complete_saved_new11_archive','file':stem+'.npz','returned':report})
    for name in NAMES:require(same(files['NEW11_BEFORE'][name],original['shared__'+name]),'all11 shared starting blocks '+name)
    before=arm.selected('paired.actual_before_checkpoint_file');after=arm.selected('paired.actual_after_checkpoint_file')
    for value,stem in ((before,'NEW11_BEFORE'),(after,'NEW11_AFTER')):
        require(value['file']==stem+'.npz' and exact({k:value[k] for k in ('bytes','sha256')},pins[stem]['archive'])
                and exact(public(value['blocks']),pins[stem]['arrays']) and value['all_eleven_arrays_read_back'] is True,
                'whole checkpoint raw NPZ and every raw array return')
    require(arm.count('paired.array_file.request')==arm.count('paired.array_file.original_file_return')
            ==arm.count('paired.array_file.complete_return')==2,'two actual gradient/direction archive write-read cycles')
    for i,stem in enumerate(('GRADIENTS_NEW11','DIRECTIONS_NEW11')):
        request=arm.selected('paired.array_file.request',i);returned=arm.selected('paired.array_file.original_file_return',i)
        complete=arm.selected('paired.array_file.complete_return',i)
        require(request['name']==returned['file']==complete['file']==stem+'.npz'
                and exact({k:returned[k] for k in ('bytes','sha256')},pins[stem]['archive'])
                and exact({k:complete[k] for k in ('bytes','sha256')},pins[stem]['archive'])
                and exact(public(complete['arrays']),pins[stem]['arrays']), 'full actual array write/return/readback identities')
        for name in NAMES:require(same(request['arrays'][name],files[stem][name]),'full requested cotangent/direction words')
    update='hard_lower.joint.complete_update_return' if arm.arm=='joint' else 'hard_lower.Direct.complete_update_return'
    p=arm.selected(update,path=('parameters',));directions=arm.selected(update,path=('directions',))
    gradients=dict(zip(NAMES,(p['text_weight'],p['text_bias'],p['numeric_weights'][0],p['numeric_biases'][0],
        p['numeric_weights'][1],p['numeric_biases'][1],p['numeric_weights'][2],p['numeric_biases'][2],
        p['drive_raw'],p['critic_weight'],p['critic_bias'])))
    for name in NAMES:
        require(same(gradients[name],files['GRADIENTS_NEW11'][name]) and same(directions[name],files['DIRECTIONS_NEW11'][name]),
                'complete reverse return and direction use same saved arrays '+name)
    owner=arm.selected(update,path=('proposal','actuator'));critic=arm.selected(update,path=('proposal','critic'))
    applied=dict(zip(NAMES,(owner['text_owner']['weight'],owner['text_owner']['bias'],
        owner['weights'][0],owner['biases'][0],owner['weights'][1],owner['biases'][1],
        owner['weights'][2],owner['biases'][2],owner['drive_raw'],critic['weight'],critic['bias'])))
    for name in NAMES:require(same(applied[name],files['NEW11_AFTER'][name]),'actual proposed owner uses exact saved AFTER '+name)
    if arm.arm=='direct':
        for name in NAMES[8:]:
            require(same(files['NEW11_BEFORE'][name],files['NEW11_AFTER'][name])
                    and bool(np.equal(files['DIRECTIONS_NEW11'][name],0).all())
                    and bool(np.equal(files['GRADIENTS_NEW11'][name],0).all()),'Direct3 inactive controls stay frozen with structural zeros')
    report={'original58':npz_report,'old23':base_report,'kernel':kernel_report,'new11':pins,
            'full_saved_reverse_arrays_joined':True,'new_gradient_direction_or_proposal_evaluations':0}
    observe({'kind':'complete_array_relation_report','returned':report})
    return {'report':report,'original':original,'new':files,'before':before,'after':after}
