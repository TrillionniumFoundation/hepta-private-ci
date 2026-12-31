"""Independent letterforms, written as centrelines. Never consumes an image."""
import numpy as np

# A grid coordinate is a pair of decimal digits, first x and then y.
# Whitespace separates vertices. Slashes lift the pen.
FORMS=(
('30 60 81 92 97 88 69 39 18 07 02 11 30',
 '40 60 81 93 96 88 69 39 18 06 03 21 40'),
('04 41 50 59',
 '03 61 70 79',
 '04 20 29',
 '05 40 49 / 19 89',
 '00 09'),
('02 11 30 60 81 92 93 84 09 99',
 '03 11 30 60 81 92 83 26 08 19 89 98',
 '01 30 70 91 93 84 17 09 99 / 26 76'),
('01 30 80 91 54 85 96 97 88 69 39 18 07',
 '02 11 30 60 81 82 73 45 75 96 97 88 69 39 18 08',
 '00 80 34 65 86 87 78 59 29 08'),
('50 06 96 / 73 79',
 '60 06 96 / 70 79',
 '20 06 96 / 73 79',
 '10 06 96 / 82 69'),
('90 20 14 44 74 85 96 97 88 69 29 08',
 '90 20 14 33 63 84 95 97 88 69 29 18 07',
 '80 20 04 24 64 85 86 78 49 19 08'),
('80 51 33 15 06 07 18 39 69 88 97 96 85 65 45 16',
 '81 60 30 11 02 07 18 39 69 88 97 96 85 64 34 05',
 '70 42 14 05 07 18 39 69 88 97 96 85 64 34 15'),
('00 90 39 / 25 85',
 '00 90 39',
 '02 00 90 29 / 15 85',
 '01 40 90 44 29'),
('45 13 12 21 40 70 81 82 73 45 16 07 18 39 69 88 97 86 45',
 '45 03 02 21 40 60 81 92 83 44 15 06 07 18 39 69 88 97 96 85 45'),
('85 54 24 13 02 11 30 60 81 92 85 68 49 19',
 '93 85 55 25 14 03 02 11 30 60 81 92 95 88 69 39 18',
 '95 65 35 14 03 02 11 30 60 81 92 95 59',
 '94 64 34 13 12 21 40 70 81 92 94 19'))
# Physical half-width of a round pen relative to digit height. Slant first,
# then stretch the clipped mark's box into the scanner's rectangular window.
STROKES=(.088,.126)
TILTS=(-.24,0.,.24)


def pen(name,path,spread,tilt):
    yy,xx=(np.mgrid[:72,:80]+.5)/48-.25
    grid=np.stack((xx,yy),2)
    dist=np.full(yy.shape,np.inf)
    width=.55 if name==1 else .76
    for stroke in path.split('/'):
        a=np.array([[int(t[0])*width,int(t[1])] for t in stroke.split()])/9.
        a[:,0]+=tilt*(a[:,1]-.5)
        for p,q in zip(a[:-1],a[1:]):
            v=q-p
            t=(((grid-p)*v).sum(2)/np.dot(v,v)).clip(0,1)
            dist=np.minimum(dist,np.sum((grid-p-t[:,:,None]*v)**2,2))
    return np.clip(.5+(spread-np.sqrt(dist))*48,0,1)


def entries():
    from retina import crop,resize
    for name,forms in enumerate(FORMS):
        for path in forms:
            for spread in STROKES:
                for tilt in TILTS:
                    mark=pen(name,path,spread,tilt)
                    yield str(name),resize(crop(mark),16,15)
