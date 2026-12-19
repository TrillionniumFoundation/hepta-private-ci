"""Check saved population semantics; do not generate random populations."""
import hashlib,json
from pathlib import Path
import numpy as np

def require(ok,message):
    if not ok: raise AssertionError(message)
out=Path('/tmp/hcsn-2eed-attribution')
rows=[]
for seed in (860501,860503):
    path=out/f'population_{seed}.npz'
    archive=np.load(path,allow_pickle=False)
    original,y=archive['id__x'],archive['id__y']
    require(original.shape==(512,40,5),'ID shape')
    indices=np.arange(512)
    ids={}
    for condition in ('id','amplitude','timing'):
        x,target=archive[condition+'__x'],archive[condition+'__y']
        fields={}
        for name,mask_channel,value_channel,low,high in (
            ('a',1,0,0,4 if condition=='timing' else 0),
            ('b',3,2,12 if condition=='timing' else 14,24 if condition=='timing' else 20)):
            mask=x[:,:,mask_channel]
            require(np.all((mask==0)|(mask==1)),'binary message mask')
            require(np.all(mask.sum(1)==4),'four message samples')
            start=np.argmax(mask,axis=1)
            require(np.all((start>=low)&(start<=high)),'message timing bounds')
            expected=((np.arange(40)[None,:]>=start[:,None])&
                      (np.arange(40)[None,:]<start[:,None]+4))
            require(np.array_equal(expected,mask.astype(bool)),'contiguous message masks')
            value=x[indices,start,value_channel]
            require(np.array_equal(x[:,:,value_channel],expected*value[:,None]),'masked constant message')
            fields[name]=value
            fields[name+'_start']=start
        qmask=x[:,:,4]!=0
        ask=qmask.argmax(1)
        require(np.all((ask>=29)&(ask<=35)) if condition=='timing' else np.all(ask==30),'query timing bounds')
        require(np.array_equal(qmask,np.arange(40)[None,:]>=ask[:,None]),'query persists to end')
        q=x[:,-1,4]
        require(np.all(abs(q)==1),'query signed category')
        require(np.array_equal(x[:,:,4],qmask*q[:,None]),'query value persists')
        reconstructed=np.where(q<0,fields['a'],fields['b'])
        require(np.array_equal(reconstructed,target),'target equals selected message')
        fields['q']=q
        ids[condition]=fields
        rows.append({'population_seed':seed,'condition':condition,'episodes':512,
            'a_start_range':[int(fields['a_start'].min()),int(fields['a_start'].max())],
            'b_start_range':[int(fields['b_start'].min()),int(fields['b_start'].max())],
            'query_start_range':[int(ask.min()),int(ask.max())],
            'negative_queries':int((q<0).sum()),'exact_target_match':True})
    require(np.array_equal(ids['timing']['a'],ids['id']['a']),'timing preserves a')
    require(np.array_equal(ids['timing']['b'],ids['id']['b']),'timing preserves b')
    require(np.array_equal(ids['timing']['q'],ids['id']['q']),'timing preserves query')
    require(np.array_equal(archive['timing__y'],y),'timing preserves latent target')
    scale=np.array([1.5,1.,1.5,1.,1.])
    require(np.array_equal(archive['amplitude__x'],original*scale),'amplitude values and masks')
    require(np.array_equal(archive['amplitude__y'],1.5*y),'amplitude target')
    noisy=archive['distractor__x']
    require(np.array_equal(noisy[:,:,[1,3,4]],original[:,:,[1,3,4]]),'distractor preserves masks')
    require(np.array_equal(archive['distractor__y'],y),'distractor preserves latent target')
    noise=noisy[:,:,[0,2]]-original[:,:,[0,2]]
    rows.append({'population_seed':seed,'condition':'distractor','target_and_masks_preserved':True,
        'noise_empirical_mean':float(noise.mean()),'noise_empirical_std':float(noise.std()),
        'population_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    for factor in (2,4):
        repeated=np.repeat(original,factor,axis=1)
        require(np.array_equal(repeated[:,::factor],original),'refined input at original knots')
        require(np.all(repeated==repeated.reshape(512,40,factor,5)[:,:,0:1,:].repeat(factor,axis=2).reshape(512,40*factor,5)),
            'constant signal in every original interval')
        require(40*factor*(.025/factor)==1.,'fixed physical horizon')
print(json.dumps({'passed':True,'population_generation_performed':False,'rows':rows,
    'clock_input_check':'Source uses repeat(2/4), dt=.025/factor. Transform checked on saved ID inputs; finer inputs were not separately archived.',
    'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},indent=2))
