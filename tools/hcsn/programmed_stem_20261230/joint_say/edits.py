"""Acoustic edits. No reference waveform, dictionary external to the page or ASR."""
import numpy as np
from resonance import Synth,TIME

CHANGE={
    1:(90,90,100),4:(83,85,98),5:(96,113,88,182),
    6:(116,71,161,108,113),7:(100,92,86,36,93),
    8:(77,58,154,50,174),9:(87,128,120,231),
    10:(88,76,64,145,48,180),
    12:(103,98,89,146,35),13:(80,63,88,112,84,145,130)
}


class Tune(Synth):
    def __init__(self,page,version=2,**opt):
        super().__init__(page,**opt)
        self.time=TIME.copy()
        self.version=version
        if version<2:return
        self.ph[11,:6]=[241,1780,2740,3510,.37,.004]
        self.ph[4,5:]=[.102,2990,2240]
        self.ph[5,4:]=[.24,.125,2900,2050]
        self.ph[6,5:]=[.25,5660,1620]
        self.ph[8,5:]=[.067,2570,1550]
        self.ph[13,:3]=[398,1960,2560]
        self.ph[14,:3]=[496,1880,2580]
        self.ph[19,:3]=[534,850,2240]
        self.ph[10,:3]=[405,1190,1530]
        self.ph[22,4:]=[.14,.068,3110,1320]
        for i,weights in CHANGE.items():
            self.bank.steps[i]=[(k,n*w/o) for (k,n),w,o in zip(self.bank.steps[i],weights,self.time[i],strict=True)]

        if version<5:return
        self.ph[11,:6]=[255,2100,2920,3500,.54,.012]
        self.ph[16,:3]=[674,1370,2480]
        self.ph[5,:6]=[311,1070,2350,3280,.21,.20]
        self.ph[18,:3]=[706,1320,2540]
        self.ph[19,:3]=[515,805,2220]
        self.ph[22,4:]=[.19,.14,3780,930]
        self.ph[3,5:]=[.16,4270,1820]
        self.ph[10,:3]=[384,1080,1510]
        self.ph[17,:3]=[449,1750,2590]
        s=self.bank.steps
        s[1][1:2]=[(16,97/0.90),(17,42/.93)]
        self.time[1]=(94,90,93,86)
        s[5][-1:]=[(5,57/1.2),(23,15)]
        self.time[5]=(101,100,90,120,100)
        s[9][-1]=(11,78/2.14)
        s[12][-2:]=[(23,44/.84),(22,16/.54)]
        s[13][-2:]=[(23,46/1.01),(22,12/1.44)]
        s[13][0]=(26,24/.95)
        if version>=6:
            self.ph[11,:6]=[265,1850,2710,3450,.49,.015]
            self.ph[5,:6]=[284,1120,2320,3290,.18,.23]
            self.ph[5,6:]=[2130,1600]
            self.ph[9,:3]=[296,698,2210]
            self.ph[13,:3]=[385,2075,2640]
            self.ph[16,:3]=[625,1380,2430]
            self.ph[18,:3]=[712,1415,2490]
            self.ph[19,:3]=[540,899,2280]
            self.ph[22,4:]=[.27,.125,3000,1120]
            s[9][0]=(11,79/.73)
            s[13][1]=(13,51/.68)
            s[13][2]=(11,77/.80)
            s[13][-1]=(22,20/1.44)


EDIT=[
 {},
 dict(loss=.65,tilt=.12,base=8,fric=.85),
 dict(loss=.78,tilt=.34,base=10,nose=.97,pace=1.10,gap=32,blend=34),
 dict(loss=.70,tilt=.12,base=1,nose=.995,pace=.94,gap=87,blend=25,lift=.23),
 dict(loss=.92,tilt=.31,base=18,nose=.91,pace=1.02,gap=60,blend=28,fric=1.2),
 dict(loss=.72,tilt=.21,base=6,nose=.50,pace=1.08,gap=41,blend=26,fric=.90),
 dict(loss=.66,tilt=.13,base=9,nose=.42,pace=1.08,gap=35,blend=27,fric=.87),
 dict(loss=.72,tilt=.14,base=2,nose=.69,pace=.92,gap=76,blend=23,fric=1.10,lift=.13)
]


def variant(page,i):
    return Tune(page,i,**EDIT[i])
