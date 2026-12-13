"""Derive an additional family from the frozen two-block source without changing it."""
def controls(code):
    changes = [
        ('"attn","delay"};', '"attn","delay","relative","hx_attn","leak_attn",'
         '"risk_bank","small_risk","matched_bank","attn_hx","attn_leak"};'),
        ("end>7", "end>15"),
        ("(mode==0||mode==3||mode==4)", "(mode==8||mode==10||mode==11||mode==13)"),
        ("blocks[j].setup(i,", """{
            // One head has explicit access to lag 1, three have varying slopes.
            int m=i;
            if(i==7)m=5;
            if(i==8)m=j?5:0;
            if(i==9)m=j?5:1;
            if(i==13)m=j?0:5;
            if(i==14)m=j?1:5;
            blocks[j].setup(m,"""),
        ("g+K+j*W);", "g+K+j*W);}"),
        ("float z=k<=t?s[i]-.0625f*(t-k):-INFINITY;", """int head=(j/T)%4;
        int lag=t-k;
        float cost=head==0?2.f*abs(lag-1):head==1?.5f*lag:head==2?.0625f*lag:.0078125f*lag;
        float z=k<=t?s[i]-cost:-INFINITY;"""),
        ("float s=0,h=m==4?0:.07494883f,ds=0,dh=0;", """
    float rho=(m==10||m==12)?.25f*(1+(d%4)):m==11?.25f:1.f;
    float s=0,h=m==4?0:.07494883f*rho,ds=0,dh=0;"""),
        ("channels(tab,s,m,k,r,dk,dr);", """if(m==12){
                // Match both forces and their derivatives at equilibrium.
                k=1.02113922f;dk=0.f;
                dr=-.66001632f;r=.07494883f+dr*s;
            }else channels(tab,s,m,k,r,dk,dr);
            r*=rho;dr*=rho;""")]
    # Remove unused single-mixer kernel so only the two-block recurrence is affected.
    code = code[:code.index("// The embedding")] + code[code.index("__global__ void residual"):]
    for key, value in changes:
        assert code.count(key) == 1, key
        code = code.replace(key, value)
    return code
def tune(base, body):
    code = controls(base)
    code = (code[:code.index("template<bool REV> __global__ void recurrent")] + body +
            code[code.index("template<bool REV> __global__ void embedding"):])
    code = code[:code.index('"relative"')] + (
        '"tune_hx","tune_small","tune_leak","tune_nocall","tune_norisk","tune_tanh"') + code[code.index('};\n__device__ void channels'):]
    code = (code[:code.index("int m=i;")] + "int m=j?5:i;\n            " +
            code[code.index("blocks[j].setup(m,"):])
    for old,new in [
        ("end>15", "end>13"),
        ("(mode==8||mode==10||mode==11||mode==13)", "(mode!=9&&mode!=12)"),
        ("P=10*K", "P=10*K+2*D"), ("P==2*K+layers*W","P==2*K+layers*W+2*D"),
        ("F delta=last;", "OK(cudaMemset(g+10*K,0,2*D*sizeof(float))); F delta=last;"),
        ("+P-K", "+9*K"),
        ("z,mixout,d,dqkv);","z,mixout,d,dqkv,w+2*W+K,dw+2*W+K);"),
        ("for(float& p:params)p=init(rng);", """for(int i=0;i<10*K;i++)params[i]=init(rng);
        if(mode==8)for(int i=P-D;i<P;i++)params[i]=-logf(7.f);"""),
        ("j<P/K;j++", "j<=P/K;j++"),
        ("i<K*(j+1);i++", "i<std::min(P,K*(j+1));i++"),
        ("?.00015f:-.00015f;", "?.00015f:-.00015f;if(j==10)d*=50;"),
        ("auto test=metric(net,data[2]);", """auto test=metric(net,data[2]);
        double rate=0,weight=0;
        for(int i=0;i<D;i++){
            rate+=(.15+.6/(1+exp(-best[10*K+i])))/D;
            weight+=2./(1+exp(-best[10*K+D+i]))/D;
        }
        printf("],\\\"dt\\\":%.7f,\\\"rho\\\":%.7f",rate,weight);"""),
        ('printf("],\\"at','printf(",\\"at')]:
        assert old in code,old
        code = code.replace(old,new)
    return code
