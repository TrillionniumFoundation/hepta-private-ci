// m=7,8 HX (different initial gains), m=9 leak, m=10 remove Call,
// m=11 Call without risk, m=12 clipped linear approximation. The slow time step stays .054.
template<bool REV> __global__ void recurrent(int m,F x,F tab,F z,F y,F g,F dx,F pars,F dp){
    int i=blockIdx.x*blockDim.x+threadIdx.x,b=i/D,d=i%D;
    float l=1/(1+expf(-pars[d])),dt=.15f+.60f*l;
    float qg=1/(1+expf(-pars[D+d])),rho=2*qg;
    bool amplifier=m==9||m==11;
    float s=0,h=amplifier?0:.07494883f*rho,ds=0,dh=0,ddt=0,damp=0;
    for(int j=0;j<T;j++){
        int t=REV?T-1-j:j,time=b*T+t,idx=time*D+d,base=time*3*D+d;
        float q=tanhf(x[base]+(t?x[base-2*D]:0.f));
        float gate=1.f+tanhf(x[base+2*D]),u=.55f*q;
        if(REV)s=t?z[idx-D]:0;
        float k=1,r=0,dk=0,dr=0;
        if(m==12){
            k=1.02113922f;
            // Match the linearized restoring force and a bounded monotone pressure.
            float w=tanhf(-.66001632f*s/.07494883f);
            r=.07494883f*(1+w);
            dr=-.66001632f*(1-w*w);
        }else if(m!=9)channels(tab,s,m==10?3:m==11?4:0,k,r,dk,dr);
        float rr=r*rho;
        dr*=rho;
        if(!REV){
            s+=dt*(-k*s-rr+h+(amplifier?rho*u:u));h+=.054f*(rr-h);
            z[idx]=s;y[idx]=gate*s;
        }else{
            float v=z[idx],a=ds+gate*g[idx];
            ddt+=a*(v-s)/dt;
            damp+=amplifier?a*dt*u:r*(.054f*dh-dt*a);
            float du=dt*a*.55f*(1-q*q)*(amplifier?rho:1);
            dx[base]=du;
            if(t==T-1)dx[base+D]=0;
            if(t)dx[base-2*D]=du;
            dx[base+2*D]=g[idx]*v*gate*(2.f-gate);
            ds=(1-dt*(k+s*dk+dr))*a+.054f*dr*dh;
            dh=dt*a+.946f*dh;
        }
    }
    if(REV){
        if(!amplifier)damp+=dh*.07494883f;
        atomicAdd(dp+d,ddt*.6f*l*(1-l));
        atomicAdd(dp+D+d,damp*2.f*qg*(1-qg));
    }
}
