"""Local luminance, chroma, aperture statistics and temporal innovations from a 20-tick mouth volume."""
import numpy as np

def maps(v):
    if v.shape[1:]!=(20,8,12,2)or not np.isfinite(v).all():raise ValueError('volume')
    y=v[...,0].astype(float)
    c=v[...,1].astype(float)
    # Remove unknown clip exposure and colour offset using the external ring.
    rim=np.ones((8,12),bool);rim[2:6,2:10]=False
    grey=y[...,rim]
    avg=grey.mean(2)
    scale=np.maximum(28.,np.std(y,axis=(1,2,3)))[:,None,None,None]
    light=(y-avg[:,:,None,None])/scale
    red=(c-c[...,rim].mean(2)[:,:,None,None])/25.
    change=light-np.mean(light,axis=1,keepdims=True)
    return light,red,change

def compact(light,red,change,kind):
    area=light[:,:,1:7,2:10]
    cent=light[:,:,2:6,3:9]
    dx=np.diff(area,axis=3);dy=np.diff(area,axis=2)
    def avg(val):return val.mean((2,3))
    def grid(val):return val.reshape(*val.shape[:2],4,2,6,2).mean((3,5)).reshape(*val.shape[:2],24)
    def vec(*args):return np.stack(args,axis=-1)
    darkness=np.maximum(-area,0.)
    teeth=np.maximum(area,0.)
    mid_chroma=red[:,:,1:7,2:10]
    rough=np.diff(cent,axis=1,prepend=cent[:,:1])
    anatomy=vec(avg(darkness),avg(teeth),avg(abs(dx)),avg(abs(dy)),avg(cent),
                        avg(mid_chroma),avg(abs(rough)))
    lgrid=grid(light)
    if kind=='area':g=lgrid
    elif kind=='motion':g=grid(change)
    elif kind=='red':g=grid(red)
    elif kind=='symmetric':
        def sym(q):
            v=q.reshape(*q.shape[:2],4,6)
            return ((v[:,:,:,:3]+v[:,:,:,::-1][:,:,:,:3])*.5).reshape(*q.shape[:2],12)
        g=np.concatenate((sym(lgrid),sym(grid(red))),axis=2)
    elif kind=='contour':
        # 12 vertical columns of darkness, 8 horizontal rows, 4 aperture summaries.
        dark=np.maximum(-light,0.)
        g=np.concatenate((dark.mean(2),dark.mean(3),vec(
            avg(cent**2),avg(mid_chroma**2),avg(change**2),avg(abs(cent[:, :, :, 1:]-cent[:, :, :, :-1])))),axis=2)
    elif kind=='spectral':
        # Spatial DCT on luminance, plus chroma. Exclude DC already captured by anatomy.
        def spatial(z):
            g=np.cos(np.arange(4)[:,None]*np.pi/8*(np.arange(8)+.5))
            h=np.cos(np.array([0,2,4,6])[:,None]*np.pi/12*(np.arange(12)+.5))
            return (g@z@h.T/96).reshape(*z.shape[:2],16)[:,:,1:13]
        g=np.concatenate((spatial(light),spatial(red)),axis=2)
    else:raise ValueError('view')
    f=np.concatenate((g,anatomy),axis=2)
    if f.shape[1:]!=(20,31):raise ValueError('feature dimension')
    return f.astype('<f4')

def port(volume,kind,offset):
    if not -4<=offset<=4:raise ValueError('offset')
    return compact(*maps(volume),kind)[:,4+offset:16+offset]
