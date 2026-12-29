"""Independent handwritten challenges. No application-specific test labels."""
from dataclasses import replace
import numpy as np
if __package__:
    from .runtime import ROLES
    from .fusion import require
    from .hia import recover
else:
    from runtime import ROLES
    from fusion import require
    from hia import recover

UNKNOWN_TEXT = (
    'quasars nebulae pulsars',
    'sonatas rondos violins',
    'quartz calcite feldspar',
    'pythagorean theorem',
    'orchids azaleas roses',
    'trombones bassoons oboes',
    'mizzenmast mainsail spinnaker',
    'ellipses parabolas hyperbolas',
)
LEXICAL_OOD = (
    'A birthday card for a friend',
    'The football referee gave a red card',
    'A full house is a poker hand',
    'The river bank collapsed',
    'My paper transfer drawing',
    'A penguin stole a shiny coin',
    'A pin on the map',
    'The station platform and the train ticket',
    'The photo on my library card is blurry',
    'How do I exchange chess pieces?',
)


def synthetic():
    i = np.arange(128,dtype=float)
    data = np.zeros((128,6))
    data[:,0] = 1.+.22*np.sin(i*2*np.pi/25.)
    data[:,4] = .65+.35*np.cos(i*2*np.pi/25.)
    return data


def negative(route):
    z = synthetic()
    err = z.copy()
    err[63,2] = np.nan
    rot = z.copy()
    rot[2,3] = 21.
    gravity = z.copy()
    gravity[:,0] += 1.4
    shock = z.copy()
    shock[11,1] += 9.
    req = route.envelope(memory=3)
    cases = [None,route.envelope(),route.envelope(no_route=1),replace(req,generation=2),
             replace(req,generation=True),replace(req,identity='00'*32),route.envelope(memory=733),
             route.envelope(memory=-1),route.envelope(memory=True),route.envelope(memory='5'),
             route.envelope(intent=''),route.envelope(intent=4),route.envelope(intent='a'*20001),
             route.envelope(intent='🫧'),route.envelope(memory=5,motion1=z,motion2=err)]
    outliers = [route.envelope(intent=s) for s in UNKNOWN_TEXT]
    outliers.extend(route.envelope(**{k:a}) for k in ROLES[1:3]
                    for a in [z.T,z[:127],z.astype(np.int32),np.zeros_like(z),err,rot,gravity,shock])
    counts = {}
    for group,items in [('contract',cases),('outside_envelope',outliers)]:
        before = route.shared.calls
        got = [route.submit(r) for r in items]
        require(all(x['status']=='refused' and not x['outputs'] for x in got) and
                route.shared.calls==before,'unroutable input entered inference')
        counts[group] = dict(n=len(items),refused=len(items),forwards=0)
    # Hard external examples are deliberately not filtered by bespoke exclusions.
    still = np.zeros_like(z)
    still[:,0] = 1.
    rotor = still.copy()
    rotor[:,5] = 2.
    spring = still.copy()
    spring[:,0] += .2*np.sin(np.arange(128)*2*np.pi/12)
    for name,queue in [('lexical_overlap',[route.envelope(intent=t) for t in LEXICAL_OOD]),
                       ('nonhuman_simulations',[route.envelope(**{k:a}) for k in ROLES[1:3]
                                                 for a in (still,rotor,spring)])]:
        got = [route.submit(r) for r in queue]
        counts[name] = dict(n=len(queue),**{k:sum(y['status']==k for y in got)
            for k in ['candidate','refused','abstain']})
    marker = route.consume(req)
    require(not marker.flags.writeable and not marker[0,:178].any() and
            np.array_equal(recover(marker)[2],[[False,False,False,True]]),'missing role output leak')
    return counts
