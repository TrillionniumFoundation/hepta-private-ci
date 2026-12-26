"""Switch one physical term at a time after selecting a quote checkpoint on validation."""
LABELS = ["intact", "K_one", "no_risk", "neither", "freeze_h", "no_carry",
          "no_lag", "half", "three_quarters", "five_quarters", "constant_K"]
GAINS = [0,2,7,8,9]


def build(code):
    from sequence.quote import KAPPA, GAIN, CENTER
    from moving.kernel import Moving
    a,r,_,_=Moving(kappa=KAPPA).channels(CENTER)
    ref = f"{GAIN*float(r):.12f}f"
    kstar = f"{1+.25*float(a)/(1+float(a)):.12f}f"
    def change(src,dst):
        nonlocal code
        assert code.count(src)==1,src
        code = code.replace(src,dst)
    change("int mode=start+(run+rep*3)%(end-start),seed=211+rep*14;",
           "int mode=((run+rep)%2==0?7:12),seed=401+rep*14;")
    change("template<bool REV> __global__ void recurrent",r"""
__device__ __constant__ int edit;
__device__ unsigned int tally[12];
template<bool REV> __global__ void recurrent""")
    change("bool amplifier=m==9||m==11;", """
    bool amplifier=m==9||m==11;
    int e=REV?0:edit;
    int down=0,below=0;
    if(e==2||e==3)rho=0;
    if(e==7)rho*=.5f;
    if(e==8)rho*=.75f;
    if(e==9)rho*=1.25f;""")
    change("float q=tanhf(x[base]+(t?x[base-2*D]:0.f));",
           "float q=tanhf(x[base]+(e!=6&&t?x[base-2*D]:0.f));")
    change("float rr=r*rho;", r"""
        if(e==1||e==3)k=1.f;
        if(e==10)k=KSTAR;
        float old=s;
        float rr=r*rho;""".replace("KSTAR",kstar))
    change("s+=dt*(-k*s-rr+h+(amplifier?rho*u:u));h+=.0135f*(rr-h);", r"""
            if(e==5)s=dt*u;
            else s+=dt*(-k*s-rr+h+(amplifier?rho*u:u));
            if(e!=4)h+=.0135f*(rr-h);
            if(e>=11){
                down+=old>-.05f && s<=-.05f;
                below+=s<=-.05f;
            }""")
    at=code.index("    if(REV){\n        if(!amplifier)")
    code=code[:at]+r"""
    if(!REV&&e>=11){
        // Replay the two states with no further forcing, including no delayed drive.
        int passes=0,early=0;
        int sub=e==11?1:4;
        for(int t=0;t<4096*sub;t++){
            float k,r,dk,dr;
            channels(tab,s,0,k,r,dk,dr);
            float old=s;
            s+=dt/sub*(-k*s-r*rho+h);
            h+=.0135f/sub*(r*rho-h);
            if(old>-.05f&&s<=-.05f){
                if(t>=2048*sub)passes++;
                else early++;
            }
        }
        float k,r,dk,dr;
        channels(tab,0.f,0,k,r,dk,dr);
        float L=k+rho*dr, tr=2.f-(dt*L+.0135f)/sub;
        float de=tr-1.f+dt*.0135f*k/(sub*sub);
        bool stable=de<1.f&&1.f+tr+de>0&&1.f-tr+de>0;
        atomicAdd(tally+0,1U);atomicAdd(tally+1,(unsigned)down);
        atomicAdd(tally+2,(unsigned)below);atomicAdd(tally+3,(unsigned)(down>=3));
        atomicAdd(tally+4,(unsigned)early);atomicAdd(tally+5,(unsigned)passes);
        atomicAdd(tally+6,(unsigned)(passes>=3));atomicAdd(tally+7,(unsigned)(passes&&passes<3));
        atomicAdd(tally+8,(unsigned)(!stable));atomicAdd(tally+9,(unsigned)(stable&&passes>=3));
        atomicAdd(tally+10,(unsigned)(!isfinite(s)||!isfinite(h)));
        atomicAdd(tally+11,(unsigned)(fabsf(s)<.001f&&fabsf(h-rho*REF)<.001f));
    }
""".replace("REF",ref)+code[at:]
    # All selections for scalar pressure changes use development data only.
    change('printf("],\\"first_ms\\":%.4f,\\"files\\":[",hit);', r'''
        printf("],\"first_ms\":%.4f,\"switches\":[",hit);
        double losses[11];
        int sel=0;
        for(int e=0;e<11;e++){
            OK(cudaMemcpyToSymbol(edit,&e,sizeof(int)));
            losses[e]=metric(net,data[1]);
            if((e==2||(7<=e&&e<=9))&&losses[e]<losses[sel])sel=e;
        }
        for(int e=0;e<11;e++){
            OK(cudaMemcpyToSymbol(edit,&e,sizeof(int)));
            double avg=0;
            for(int i=2;i<19;i++)avg+=metric(net,data[i])/17;
            printf("%s[%.8f,%.8f]",e?",":"",losses[e],avg);
        }
        printf("],\"choice\":%d,\"release\":[",sel);
        for(int e=11;e<=12;e++){
            OK(cudaMemcpyToSymbol(edit,&e,sizeof(int)));
            unsigned int stats[12]={};
            OK(cudaMemcpyToSymbol(tally,stats,sizeof(stats)));
            for(int i=2;i<19;i++){send(net,data[i].data());net.eval();}
            OK(cudaMemcpyFromSymbol(stats,tally,sizeof(stats)));
            printf("%s[",e==11?"":",");
            for(int j=0;j<12;j++)printf("%s%u",j?",":"",stats[j]);
            printf("]");
        }
        int zero=0;
        OK(cudaMemcpyToSymbol(edit,&zero,sizeof(int)));
        printf("],\"files\":[");''')
    return code
