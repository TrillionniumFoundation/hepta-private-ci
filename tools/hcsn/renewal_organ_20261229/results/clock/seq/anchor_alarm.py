"""Optional early rejection. Separate 1% family budget for alarm false positives."""
from seq_anchor import Book,Audit,MIX,DEN,Cell,check,integer,step

class Screen(Audit):
    def __init__(self,j,weights,relative,engine=None,mode='python'):
        super().__init__(j,weights,relative,engine,mode)
        self.alarmH=100*j*(j+1)*(3+3*len(self.weights))
        T=8*self.alarmH
        self.abase=T.bit_length()-1
        self.at=((T<<57)+(1<<self.abase)-1)>>self.abase
        self.shadow={c:Cell()for row in [self.gains]+self.keep for c in row}
        self.harm=False
        self.alarm_steps=self.alarm_vm=0
        self.frozen=False
    def advance(self,route,k,refs,candidate):
        check(not self.harm and not self.frozen,'closed')
        refs=tuple(map(integer,refs))
        k=integer(k);route=integer(route)
        if candidate is not None:candidate=integer(candidate)
        check(0<=k<len(self.weights))
        todo=[(row[i],i,row is self.gains) for row in
             ([self.gains,self.keep[k]]if route==MIX else[self.keep[k]])
             for i in range(3)if row[i].hit is None]
        # If the second stream faults, no positive result can be used.
        result=super().advance(route,k,refs,candidate)
        self.frozen=True
        self.passed=False
        cache={}
        for c,i,global_gain in todo:
            m=refs[i]
            if global_gain:
                g=candidate.bit_count()-m.bit_count()
                pos=self.gtab[0,g]  # 1 + lambda*(gain - 1/512)
            else:
                k0=m.bit_count()if self.relative else 2
                if not k0:continue
                r=(m&~candidate).bit_count()
                # Fifth stake is exactly one. All copies give one strategy of weight one.
                pos=(self.loss[k0,r][4],)*8
            f=tuple(2*DEN-x for x in pos)
            v=self.shadow[c]
            key=(v.state,f)
            if key not in cache:
                out=step(v.state,f,self.abase,self.at)
                if self.h and (self.mode=='full'or out[2]or (self.n-1)%4096==0):
                    native=step(v.state,f,self.abase,self.at,self.h)
                    check(native==out,'alarm')
                    out=native
                    self.alarm_vm+=1
                cache[key]=out
            v.state,total,cross=cache[key]
            if cross:
                v.hit=self.n
                self.harm=True
        self.alarm_steps+=len(cache)
        self.passed=result and not self.harm
        self.frozen=False
        return self.passed
    def recommend(self):
        if self.harm or self.frozen:return None
        return super().recommend()
    def report(self):
        return dict(**super().report(),harm=self.harm,alarm_threshold=self.alarmH,
            alarm_steps=self.alarm_steps,alarm_vm=self.alarm_vm)

class ScreenBook(Book):
    def open(self,candidate):
        check(not self.live and self.pending is None and type(candidate)is str and candidate,
              'open candidate')
        self.gate=Screen(self.j+1,self.weights,self.relative,self.engine,self.mode)
        self.j+=1
        self.candidate=candidate
        self.live=True
    def observe(self,uid,k,p,a,s,c):
        result=super().observe(uid,k,p,a,s,c)
        if self.gate.harm:self.live=False
        return result
