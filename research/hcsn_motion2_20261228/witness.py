"""Independent, analytic witnesses of order changes. No public sample files needed."""
import json
import numpy as np
if __package__:
    from . import motion2 as m
else:
    import motion2 as m


def analytic():
    # Signal geometry fully independent of the human recordings.
    t = 2*np.pi*np.arange(128)/25.
    x = []
    for axis in range(3):
        for phase in [-np.pi/2,np.pi/2]:
            a = np.zeros((128,6))
            a[:,0] = 1.+.22*np.sin(t)
            a[:,axis+3] = .65+.35*np.sin(t+phase)
            x.append(a)
    return np.array(x)


def check():
    x = analytic()
    v = m.codes(x)
    v2 = m.codes(x,'reverse')
    odd = [11,15,16]
    expected = v.copy()
    expected[:,odd] *= -1
    m.require(np.array_equal(v2,expected),'parity')
    m.require(np.array_equal(m.codes(x,'acc_only'),np.repeat(m.codes(x,'acc_only')[:1],6,axis=0)),
              'fixed accelerometer')
    a,b = m.ideal(v)
    s = m.score(a,b)
    w = m.choose(s)
    changed_phase = int(np.sum(w[::2]!=w[1::2]))
    changed_axis = int(np.sum(np.ptp(w.reshape(3,2).astype(int),axis=0)>0))
    reverse = m.choose(m.score(*m.ideal(v2)))
    changed_direction = int(np.sum(reverse!=w))
    return dict(axes=3,winners=(w+1).tolist(),reversed=(reverse+1).tolist(),
                phase_pairs_changed=changed_phase,phase_settings_with_axis_effect=changed_axis,
                reversals_changed=changed_direction,
                minimum_margin=float(np.diff(np.sort(s,axis=1)[:,-2:],axis=1).min()))


if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True,indent=2))
