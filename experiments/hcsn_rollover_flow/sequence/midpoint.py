"""Midpoint training with exact discrete adjoints on both free and locked coordinates."""
from sequence.bank import build as bank


def build(code):
    code=bank(code)
    code=code.replace("if(j==10)d*=50;", "if(j==10)d*=25;")
    def change(old,new):
        nonlocal code
        assert code.count(old)==1,old
        code=code.replace(old,new)
    change("else z=get(H);","else z=get(2*H);")
    start=code.index("        dr*=rho;\n        if(!REV)")
    end=code.index("    if(!REV&&(e==11",start)
    code=code[:start]+r"""
        dr*=rho;
        if(REV)h=z[idx+H];else z[idx+H]=h;
        float f=-k*s-rr+h+u, sm=s+.5f*dt*f, hm=h+.00675f*(rr-h);
        float km,rm,dkm,drm;
        channels(tab,sm,0,km,rm,dkm,drm);
        float fm=-km*sm-rm*rho+hm+u;
        if(!REV){
            s+=dt*fm;
            h+=.0135f*(rm*rho-hm);
            if(e==11||e==12){
                down+=old>-.05f&&s<=-.05f;
                below+=s<=-.05f;
            }
            z[idx]=s;y[idx]=expm1f(s);
        }else{
            float a=ds+expf(z[idx])*g[idx];
            float bmid=dt*a-.0135f*dh;
            float amid=-dt*a*(km+sm*dkm)-bmid*drm*rho;
            float bstart=.5f*dt*amid-.00675f*bmid;
            float drive=dt*(a+.5f*amid);
            ddt+=a*fm+.5f*amid*f;
            damp-=bmid*rm+bstart*r;
            float du=drive*.55f*gate*(1-q*q);
            dx[base]=du;
            if(t==T-1)dx[base+D]=0;
            if(t)dx[base-2*D]=du;
            dx[base+2*D]=drive*.55f*q*gate*(2.f-gate);
            ds=a+amid*(1-.5f*dt*(k+s*dk))-bstart*dr;
            dh+=bmid+bstart;
        }
    }

"""+code[end:]
    change("""s+=dt/sub*(-k*s-r*rho+h);
            h+=.0135f/sub*(r*rho-h);""",r"""float sm=s+.5f*dt/sub*(-k*s-r*rho+h);
            float hm=h+.00675f/sub*(r*rho-h);
            channels(tab,sm,0,k,r,dk,dr);
            s+=dt/sub*(-k*sm-r*rho+hm);
            h+=.0135f/sub*(r*rho-hm);""")
    change("""float L=k+rho*dr, tr=2.f-(dt*L+.0135f)/sub;
        float de=tr-1.f+dt*.0135f*k/(sub*sub);""",r"""
        float tau=-(dt*(k+rho*dr)+.0135f)/sub,det=dt*.0135f*k/(sub*sub);
        float tr=2.f+tau+.5f*tau*tau-det;
        float de=1.f+tau+.5f*tau*tau+.5f*tau*det+.25f*det*det;""")
    return code
