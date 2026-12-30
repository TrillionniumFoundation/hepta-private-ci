"""Four directly written ACT rows for a restricted, multilingual stock operation."""
from mobile_next_model import Model,canonical,digest
from mobile_next_runtime import check
from mobile_next_nlx_text import analyze

KINDS=('set','add','sub','total')
# Flags 0..4 encode set, increase, decrease, total, endpoint. Each veto
# (missing or multiple labels, invalid amount, hazard, unsupported word,
# reserve-only scope, missing instruction, conflict) penalizes every row.
W=tuple(tuple(row)+(-1536,-1536,-1536,-800,-1536,-1536,-1536,320,320) for row in (
    (1024,0,0,-640,1024),(0,1024,0,-640,-640),
    (0,0,1024,-640,-640),(0,0,0,1024,0)))
OPS=((0,1,0),(1,1,0),(1,-1,0),(0,1,-1))
MINIMUM=800
MARGIN=300


class Linguistic(Model):
    def __init__(self,repo,folder):
        super().__init__(repo,folder)
        np=self.np
        core=self.cell.core
        d=self.cfg.width
        p=core.r.program_for('0.1B')
        self.lang=dict(self.w)
        drive='blocks.0.drive.weight'
        act='heads.ACT.weight'
        for name in (drive,act):
            self.lang[name]=self.w[name].copy()
        projection=self.w['input_projection.weight'].astype('float64')
        gain=(64/d)*np.sqrt(1/64+self.cfg.rms_eps)*core.GAIN
        slots=np.eye(d,dtype='<f4')[-len(core.ROLES):][:4]
        for i,row in enumerate(W):
            target=np.zeros(32)
            target[:14]=5*np.array(row)
            self.lang[drive][i]=(target@projection.T*gain).astype('<f4')
            self.lang[act][i]=slots[i]
        check(self.lang[act].shape==(4,1024) and not self.lang['heads.ACT.bias'].any(),'ACT shape')
        self.info['linguistic']=core.digest(self.lang,p)
        self.info['edits']=sum(int(np.count_nonzero(self.w[k]!=self.lang[k])) for k in (drive,act))
        check(core.digest(self.w,p)==self.info['android'],'sibling drift')

    def linguistic(self,q,screen,ablate=False):
        bits,slot,n=analyze(q,screen)
        np=self.np
        x=np.zeros((1,1,32))
        x[0,0,:14]=np.asarray(bits)/5.
        x[0,0,31]=np.sqrt(1.-(x*x).sum())
        h=self.cell.dense_history(self.lang,self.cfg,x.astype('<f4'))[:,0]
        rows=self.lang['heads.ACT.weight']
        raw=h@(np.zeros_like(rows) if ablate else rows).T
        result=dict(bits=bits,slot=slot,n=n,projection=digest(raw.tobytes()),hia=0)
        try:
            scores,err=self.cell.core.decode(raw)
        except ValueError as e:
            check(ablate and not np.any(raw) and str(e)=='outside numerical readout tolerance','NL codebook')
            return None,dict(result,why='no_head')
        decoded=scores[0].tolist()
        ref=[sum(a*b for a,b in zip(bits,row,strict=True)) for row in W]
        check(not ablate and decoded==ref,'NL projection')
        choose=self.cell.hia_action.choose
        op,readback=choose([[v] for v in decoded],[1],MINIMUM,MARGIN)
        check(readback==decoded,'NL HIA')
        result.update(scores=decoded,error=float(err.max()),hia=1)
        if op<0:
            return None,dict(result,why='intent_refusal')
        check(0<=slot<6 and 0<n<1000,'operand profile')
        node=screen[slot]
        stock=node['stock']
        label=node['label']
        valid,amount=choose([[stock,n,node['reserve']]],list(OPS[op]),1,1)
        value=amount[0]
        result.update(op=KINDS[op],value=value,hia=2)
        legal,verdict=choose([[int(valid==0),int(value<1000),int(value!=stock)]],[1,1,1],3,1)
        result['hia']=3
        if legal<0:
            return None,dict(result,why='value_refusal')
        return (label,value),dict(result,why='parsed')

    def bind(self,screen,parsed,proposal):
        # Bind once more to a separately retained row index before dispatch.
        req=parsed['slot']
        same=int(proposal==req)
        index,values=self.cell.hia_action.choose([[int(0<=proposal<6),same,
            int(screen[req]['enabled'] and screen[req]['clickable'])]],[1,1,1],3,1)
        return index==0,values[0]


def analytic(q,screen):
    """Development check over lexical inputs. No runtime fallback to this calculation."""
    f,i,n=analyze(q,screen)
    z=[sum(a*b for a,b in zip(row,f,strict=True)) for row in W]
    old=max(z)
    if old<MINIMUM or old-sorted(z)[-2]<MARGIN:
        return ('refuse',None,None)
    j=z.index(old)
    node=screen[i]
    amount=sum(a*b for a,b in zip(OPS[j],[node['stock'],n,node['reserve']],strict=True))
    if not 1<=amount<=999 or amount==node['stock']:
        return ('refuse',None,None)
    return (KINDS[j],node['label'],n)
