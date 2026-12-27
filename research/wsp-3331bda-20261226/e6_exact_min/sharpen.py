"""Sparse penalty planes on the reduced row coordinates."""
from cardinality import *
from unittest.mock import patch
import cardinality
from math import comb
import time

PLANES={
  6: [-2380,12518,1643,-12885,902],
  14:[-2203,14390,1535,-14609,846],
  31:[-4224,18941,2942,-19632,1604],
  34:[3287,-16192,-2169,16000,-1267]}


def controls(key,far):
    if far:return control(key,far)
    if key=='627':
        return 5,F(11,1000),{6:15,8:3,14:5,29:1,31:25,34:4}
    return 5,F(11,1000),{6:12,14:2,31:18,34:3}


def poles(X,price,k0,dense,far):
    if not dense or far:
        return '0\n'*48
    Q=dense_coordinates(X)
    output=[]
    for i in range(48):
        lines=[]
        if i in PLANES:
            for weight in range(7,26):
                coeff=[F(z*weight,200000) for z in PLANES[i]]
                def product(matrix):
                    return [dot([matrix[j][t] for j in (0,1,3,5,7)],coeff)
                            for t in range(len(matrix[0]))]
                latent=pack(product(Q)[:5])
                vals=sorted([q*q for q in product(X)],reverse=True)
                c=sum(vals[:k0])+sum(max(0,z-price)for z in vals[k0:])
                lines.append(' '.join(map(str,latent+[ceil(c*U)+7])))
        output+=[str(len(lines))]+lines
    return '\n'.join(output)+'\n'


def enhanced():
    src=modified_cpp()
    changed=[
        ('I target,penalty,dense;', '''I target,penalty,dense;
I polar[48][24][6],npolar[48];'''),
        ('int cases=int(bounded(1,8192));','''for(int a=0;a<48;a++){
            npolar[a]=bounded(0,24);
            insist(dense||npolar[a]==0);
            for(int q=0;q<npolar[a];q++)for(int j=0;j<6;j++)polar[a][q][j]=bounded(-100*U,100*U);
        }
        int cases=int(bounded(1,8192));'''),
        ('Z slack=prod(target,U)-current;', '''Z correction=0;
    if(dense&&current>prod(target,U)){
        for(int j=0;j<npolar[neuron];j++){
            I *cut=polar[neuron][j];
            Z add=-prod(U,cut[5]);
            for(int k=0;k<5;k++){
                I lo=box.lo[k],hi=box.hi[k];
                add+=min(2*prod(cut[k],lo)-sq(lo),2*prod(cut[k],hi)-sq(hi));
            }
            correction=max(correction,add);
        }
    }
    Z slack=prod(target,U)-current+correction;''')]
    for a,b in changed:
        assert src.count(a)==1
        src=src.replace(a,b)
    return src


def full_group(key,far):
    X=reference(key)[0]
    cutoff,price,_=controls(key,far)
    with patch.object(cardinality,'control',controls):
        result,pair=create(key,far)
    final=[]
    for mode,planned,text in pair:
        p=text.split()
        position=10*91+10*48+4*48+48+40+2
        assert p[position]==str(len(planned))
        extra=poles(X,price,cutoff,mode,far)
        p.insert(position,extra)
        final.append((mode,planned,' '.join(p)+'\n'))
    return result,final


def executable(d):
    with patch.object(cardinality,'modified_cpp',enhanced):
        return build_total(d)
