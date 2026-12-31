"""Explicit development choices for nasalization, releases and glide timing."""
from edits import Tune,EDIT
from resonance import SHIFT
import numpy as np


class Articulate(Tune):
    def __init__(self,page,j):
        super().__init__(page,5,**EDIT[5])
        self.j=j
        self.loss,self.tilt,self.base,self.nose,self.pace,self.gap,self.blend,self.fric,self.lift=[
            (.70,.13,4,.93,.97,54,23,1.04,.18),
            (.66,.12,4,.95,1.03,81,21,1.02,.08),
            (.80,.18,2,.93,1.07,65,22,.86,.17),
            (.60,.12,7,.80,.98,57,30,.90,.10),
            (.67,.18,8,.85,1.03,28,26,1.07,.13),
            (.64,.08,11,.92,1.08,49,29,.94,.06),
            (.76,.24,2,.90,.90,72,22,.82,.07),
            (.71,.13,15,.89,.95,52,21,.91,.11)
        ][j-8]
        self.ph[5,4:]=[.19,.20,2910,1730]
        self.ph[11,:6]=[
            (255,1720,2720,3420,.53,.009),(265,1250,2750,3400,.62,.009),
            (270,1560,2690,3500,.48,.005),(275,1960,2840,3440,.63,.013),
            (290,1640,2620,3170,.44,.017),(260,1390,2820,3550,.52,.009),
            (240,1840,2720,3420,.48,.009),(268,1780,2540,3390,.63,.007)
        ][j-8]
        self.ph[9,:5]=[300,705,2470,3300,.38]
        self.ph[16,:3]=[655,1210,2460]
        self.ph[17,:3]=[493,1570,2480]
        self.ph[13,:3]=[395,1980,2610]
        self.ph[18,:3]=[734,1290,2450]
        self.ph[26,:6]=[370,1740,2480,3390,.24,.26]
        self.ph[26,6:]=[4000,1380]
        self.ph[22,4:]=[.15,.14,4060,1490]
        self.ph[19,:3]=[546,888,2290]
        self.ph[10,:3]=[366,1160,1500]
        self.ph[4,5:]=[.14,3050,1800]
        self.ph[23,4]=.056

    def steps(self,ids):
        seq=super().steps(ids)
        n=self.j-8
        weights={
            1:[(9,[58,52,70,75,69,74,57,64][n]),(16,[112,125,121,113,97,132,118,104][n]),
               (17,[22,30,39,20,24,32,28,27][n]),(11,[109,77,100,89,121,113,126,111][n])],
            4:[(4,96),(19,131),(10,94)],
            7:[(2,91),(15,86),(5,55),(17,46),(11,84)],
            9:[(11,78),(18,94),(13,60),(11,[91,81,80,76,95,63,103,89][n])],
            10:[(9,71),(14,112),(13,44),(0,64),(6,23),(8,23)],
            13:[(26,21),(13,50),(11,72),(18,117),(13,52),(23,42),(22,22)]}
        out=[seq[0]]
        for k,w in enumerate(ids):
            if k:out.append((0,self.gap*(1.5 if k==1 else 1)))
            out.extend(weights.get(w,super().steps([w])[1:-1]))
        return out+[seq[-1]]


def explore(page,bundle):
    from measure import ISOLATED,phrase,DEV,cut,signal
    from judge import judge
    result={}
    with judge(bundle) as j:
        for i in range(8,16):
            e=Articulate(page,i)
            rows=[]
            for ref in ISOLATED+phrase(DEV):
                pcm=e(ref)
                if ref in ISOLATED:pcm=cut(pcm)
                rows.append([ref,j.transcript(pcm)[0],signal(pcm)[-1]])
            result[i]=rows
            print(i,'|'.join(x[1] for x in rows),flush=True)
    return result
