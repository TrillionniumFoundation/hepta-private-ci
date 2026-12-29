"""Offline, fixed-version projection. No project programs are imported or executed."""
import base64
from hashlib import sha1, sha256
import json
import lzma
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
D=HERE.parent/'new178'
PREVIOUS='6bb85878eed3cacb0e1f11a18efcae0d610e734e'
HEAD='89d163d27b29ea433cd22a4e784b2340d008d18f'
BASE='dcf21de7635ae7f295f87748bee040bc49f62bd5'
PFX='experiments/multimodal_output_portfolio/'
R=PFX+'sampled_root_training_20261228/'
S=PFX+'initial_state_hcsn_sampling_20261228/'
RECEIPT='research/ndu_portfolio_audit_20261228/R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json'
BIND='686f32625b2f49675d2ddb22a64e8279c959a7174f487a40b21b16da14c8e24b'
DIFF='8f389961e508d329076bddd50fcd81de918b9b96a0e8ccaba861b9bf9afd33a4'
IMAGES={R+'sampling_qualification.png',R+'sampling_qualification.svg'}
H=lambda b:sha256(b).hexdigest()
B=lambda b:sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
meta=lambda b:dict(sha256=H(b),bytes=len(b))
select=lambda d,*keys:{k:d[k] for k in keys}

# Only allow known public numeric outputs, two qualification commands and test summaries.
ALLOW={S+x for x in ('QUALIFICATION.json','qualification_stdout.log','qualification_stderr.log')}
ALLOW |= {R+x for x in ('cloud_comparison.json','independent_review_tests.log')}
ALLOW |= {R+t+'_'+device+ext for device in ('local','colab')
          for t,ext in [('experiment','.log'),('qualification','.json'),('results','.json'),('tests','.log')]}


def need(value, name):
    if not value:
        raise ValueError(name)


def projection():
    b=(D.parent/'delta178.json').read_bytes()
    need(H(b)==DIFF,'delta identity')
    d=json.loads(b)
    need(d['oldh']==PREVIOUS and d['newh']==HEAD and d['total']==len(d['changes'])==5
         and len(d['files'])==31,'version interval')
    blobs={}
    material={}
    for f in d['files']:
        path=f['filename']
        need(f['status']=='added' and path not in blobs and
             (path.startswith((R,S)) or path==RECEIPT), 'delta layout')
        blobs[path]=f['sha']
        if path in IMAGES:
            continue
        folder='hcsn' if path.startswith(S) else 'root'
        p=D/folder/Path(path).name
        need(not p.is_symlink() and p.is_file(),'fixed local object')
        raw=p.read_bytes()
        need(B(raw)==f['sha'], 'Git blob '+path)
        material[path]=raw
    need(len(material)==29 and set(blobs)-set(material)==IMAGES,'available blobs')
    fetch=lambda name:json.loads(material[name])
    roots=fetch(R+'ARTIFACTS_SHA256.json')
    hcsn=fetch(S+'ARTIFACTS_SHA256.json')
    deps={}
    for i,(key,val) in enumerate(hcsn['dependencies'].items()):
        path=D/f'deps/{i}.py'
        need(not path.is_symlink() and path.is_file() and i<3,'exact dependency list')
        b=path.read_bytes()
        need(H(b)==val['sha256'],'dependency '+key)
        deps[key]=dict(position=i,git_blob_calculated=B(b),**meta(b))
    need(len(deps)==3,'dependencies')
    receipt=fetch(RECEIPT)
    need(H(material[RECEIPT])==BIND,'joint execution record')
    # The two receipt files are never copied. Keep only explicit scientific fields.
    summary=select(receipt,'schema','provider','state','source_sha256','source_bytes','phase_exit_codes',
                   'actual_spec','bundle_all_passed','scientific_source_sha256','qualification_elapsed_seconds',
                   'missing_expected_artifacts','release_phase','science_submit_attempts')
    summary['outcome']=select(receipt['outcome'],'compute_succeeded','provider_terminal_state')
    summary['artifacts']={k:select(v,'sha256','size') for k,v in receipt['artifact_manifest'].items()
                          if k.endswith(('.zip','.json'))}
    summary['steps']=[select(s,'name','entry','exit_code','timed_out','missing_expected_files','artifact',
                             'stdout_sha256','stderr_sha256','elapsed_seconds') for s in receipt['qualification_steps']]
    cloud=select(fetch(S+'CLOUD_VERIFICATION.json'),'source_identity','archives','qualified_artifacts',
                 'execution_receipt','all_passed','max_full_parameter_gradient_error','actual_horizons',
                 'actual_four_step_update','timings_seconds')
    review=fetch(S+'INDEPENDENT_REVIEW.json')
    static_review=dict(status=review['status'],source=review['source_sha256'],
                       torch_run=review['execution']['torch_executed_in_this_review'])
    root_review=select(fetch(R+'independent_review_receipt.json'),'source_sha256','returncode')
    # Source locations prove how the stored trajectory indices and single update are defined.
    def occurrence(name,phrase):
        matches=[i for i,line in enumerate(material[name].decode().splitlines(),1) if phrase in line]
        need(len(matches)==1,'static scope '+name)
        return matches[0]
    loc=dict(gradient_append=occurrence(R+'experiment.py','gradients.append(gradient)'),
             loss_append=occurrence(R+'experiment.py','losses.append(model.exact()'),
             projection=occurrence(R+'experiment.py','np.clip(theta-.5*gradient'),
             horizon4_model=occurrence(S+'qualify.py','trainer = SampledInitialStatePortfolio('),
             train_call=occurrence(S+'qualify.py','update = train_step('),
             optimizer_step=occurrence(S+'model.py','optimizer.step()'))
    note=dict(base=PREVIOUS,head=HEAD,delta_sha256=DIFF,commits=d['changes'],blobs=blobs,
              metadata={p:meta(v) for p,v in material.items()},dependency_map=deps,
              root_manifest=select(roots,'source_base_sha','files','frozen_runner','colab_bundle_sha256',
                                   'shared_public_execution_receipt'),
              hcsn_manifest=select(hcsn,'source_base_sha','files','dependencies','related_execution_receipt'),
              joint=summary,hcsn_readback=cloud,hcsn_static_review=static_review,root_review=root_review,
              source_lines=loc)
    retained={p:material[p].decode() for p in sorted(ALLOW)}
    return note,retained


def read_outputs():
    b=base64.b64decode((HERE/'science.xz64').read_bytes().strip(),validate=True)
    return json.loads(lzma.decompress(b))


if __name__=='__main__':
    note,outputs=projection()
    need(note==json.loads((HERE/'sources.json').read_bytes()) and outputs==read_outputs(),'projection')
    print('Original workspace OK: 29 Git blobs, 3 dependencies, shared execution, 13 archived outputs')
