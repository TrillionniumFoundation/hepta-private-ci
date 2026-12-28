"""Decode a bound selector to an ordinary, reversible float32 head patch."""
from schedule import *

def install(teacher,raw):
    meta=json.loads((SLOT_BASE/'schedule.json').read_text())
    if canonical(teacher)!=meta['teacher']:raise ValueError('wrong model')
    mask=mask_from(raw)
    profile=meta['profile']
    book=encode(*obtain(),profile)
    if hashlib.sha256(book).hexdigest()!=meta['codebook_sha']:raise ValueError('wrong codebook')
    center,axes=decode(book,profile)
    child=assign(teacher,emit(center,axes,POWER,mask))
    patch=receipt(teacher,child)
    assert canonical(replay(patch,replay(patch,teacher),True))==canonical(teacher)
    return dict(profile=profile,selector=raw.hex(),mask=mask,codebook_sha=meta['codebook_sha'],patch=patch)

def process(args):
    p,t,*_=inputs(args.archive,args.index)
    if args.verify:
        meta=json.loads((SLOT_BASE/'schedule.json').read_text())
        for row in meta['direct_scores']:
            value=install(t,wire(row['mask']))
            assert value['patch']['model']==row['model']
        try:install(p,wire(0))
        except ValueError:pass
        else:raise AssertionError('accepted wrong teacher')
        print('verified compact heads including rejection of the original unedited model')
    else:
        if args.mask is None:raise ValueError('pass --mask or --verify')
        print(json.dumps(install(t,wire(args.mask)),sort_keys=True,separators=(',',':')))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    cmd=parser()
    cmd.add_argument('--mask',type=int)
    process(cmd.parse_args())
