"""Weight-resident state. Shared with the SAIL pages. No feedback files or fitted tables here."""
from pathlib import Path
import sys,json
from copy import copy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import sail_organ as a
import compose_physical as c
from compose_physical import r,h,need

ROWS=np.array([329,687,166,689,341,7,149,867,262,400,616,294,722,926,274,742,404,612,934,136,880,216,800,611,183,833,268,748,673,172,844,94,922,174,842,357,351,346,670,188,828,423,593,295,721,190,826,67,949,872,76,940,297,366,650,79,937,33,983,812,272,744,719,394,622,467,549,88,928,130,886,22,994,209,807,65,951,754,34,53,963,15,1001,327,419,597,28,988,204,506,510,173,843,148,868,692,290,495,521,302,714,187,829,283,733,275,741,358,658,442,574,210,806,83,933,446,235,781,48,968,372,644,332,684,185,229,787,450,566,95,921,369,214,802,581,19,997,196,820,323,693,186,830,904,494,522,469,547,16,1000,930,267,749,402,614,361,655,265,751,115,901,354,662,21,995,460,556,146,870,142,874,244,772,362,654,255,761,233,783,54,962,242,774,347,669,38,978,30,986,325,691,55,961,218,798,192,824,482,534,418,598,278,738,284,732,239,777,194,822,31,985,106,910,168,848,195,821,342,674,340,676,429,587,389,310,706,406,677,47,969,175,841,478,538,707,227,789,316,700,309,98,492,524,153,82,413,603,468,548,412,604,160,856,285,731,425,591,78,938,45,971,232,784,424,592,407,422,594,387,289,727,74,942,116,900,324,144,281,735,270,746,138,878,629,408,608,326,690,487,529,134,882,156,860,448,568,152,864,189,827,266,750,46,970,379,637,99,917,480,536,171,845,43,973,219,797,343,120,896,331,685,368,648,42,974,44,972,158,858,396,620,393,623,18,998,353,663,279,737,476,540,100,916,831,162,854,299,717,306,710,126,890,109,907,125,891,121,895,85,931,320,696,367,649,238,778,434,582,71,945,315,701,178,838,236,17,999,502,514,276,740,41,403,613,57,959,202,814,122,894,35,981,193,823,260,756,609,240,776,73,943])
COLUMNS=c.COLS
FIELD=np.ix_(ROWS,COLUMNS)

def check_rows(m,groups,b):
    need(len(ROWS)==len(set(ROWS))==401 and not set(ROWS)&(set(a.ROW)|set(r.ROWS)|set(c.f.OUT)),'overlap')
    need(not m.w[c.KEY][ROWS].any(),'rows already occupied')
    p=m.w['input_projection.weight'][ROWS].astype(float)
    gap=float(abs(np.vstack(groups).astype(float)@p.T).min())
    leak=float(b['leak']*(1023/64)/15)
    need(gap>2**-14 and leak<2**-38,'layout')
    return dict(rows=len(ROWS),columns=len(COLUMNS),gap=gap,leak=leak)

def pack(counts,W,epoch):
    y=np.asarray(counts)
    w=np.asarray(W)
    need(type(epoch) is int and 0<=epoch<=1023,'epoch')
    need(y.shape==(64,48) and y.dtype.kind in 'iu' and 0<=y.min() and y.max()<=1023,'counts')
    need(w.shape==(8,16) and w.dtype.kind in 'iu' and 0<=w.min() and w.max()<16,'programs')
    return np.r_[y.ravel(),w.ravel(),[epoch]*8].reshape(8,401).astype('i8')

def unpack(v):
    data=v.ravel()
    epoch=int(data[-1])
    counts=data[:3072].reshape(64,48).copy()
    table=data[3072:3200].reshape(8,16).tolist()
    need(np.array_equal(pack(counts,table,epoch),v),'header')
    need((counts[:,:16]>=counts[:,16:32]).all() and (counts[:,:16]>=counts[:,32:]).all(),'inconsistent')
    return counts,table,epoch

def read(m):
    x=c.keys()
    y=h.m.dense_history(m.w,m.cfg,x[:,None])[:,0]
    p=m.w['input_projection.weight'][ROWS].astype(float)
    v=(y[:,ROWS].astype(float)-x.astype(float)@p.T)*64/r.UNIT
    z=np.rint(v)
    err=float(abs(v-z).max())
    need(err<.25 and 0<=z.min() and z.max()<=1023,'field ambiguous')
    return z.astype('i8'),err

def install(m,new,old=None):
    unpack(new)
    target=new.T.astype('<f4')*(c.gain(m)/np.float32(64))
    if old is not None:
        need(np.array_equal(read(m)[0],old),'stale transition')
    child=copy(m)
    child.w=dict(m.w)
    out=child.w[c.KEY]=m.w[c.KEY].copy()
    before=out[FIELD]
    out[FIELD]=target
    out.flags.writeable=False
    changed=int(np.count_nonzero(out.view('<u4')!=m.w[c.KEY].view('<u4')))
    need(changed==np.count_nonzero(before.view('<u4')!=target.view('<u4')),'scope')
    values,err=read(child)
    need(np.array_equal(values,new),'field roundtrip')
    return child,changed,err
