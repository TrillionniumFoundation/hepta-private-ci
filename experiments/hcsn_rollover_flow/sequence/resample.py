"""Release a continuous terminal quote into a fresh autonomous cell, without labels."""
def prepare(code):
    def change(a,b):
        nonlocal code
        assert code.count(a)==1,a
        code=code.replace(a,b)
    change("seed=607+rep*14","seed=709+rep*14")
    change("__global__ void probe(", "__constant__ float cuts[16];\n__global__ void probe(")
    change("u=gain*.55f*", "u=.55f*")
    change("if(j==T-1)q=expm1f(s);",r"""if(j==T-1){
            q=expm1f(s);
            if(gain>0){
                q-=cuts[i%M];
                s=.0325f+.0225f*tanhf(gain*q);
                h=.12265590746f;
            }
        }""")
    st=code.index("    float gains[]=")
    end=code.index("        int active=0,changed=0;",st)
    code=code[:st]+r"""
    printf("],\"memory\":[");
    float offsets[M]={};
    for(int j=0;j<5;j++){
        int sub=j==4?4:1;
        float gain=j==0?0:j==2?8:64;
        if(j==2){
            // The positive scaling in arm 1 does not change its immediate quote.
            for(int i=0;i<M;i++){
                vector<float> q;
                for(int k=0;k<nt;k++)q.push_back(feat[(k*M+i)*NF]);
                std::sort(q.begin(),q.end());
                offsets[i]=.5f*(q[nt/2-1]+q[nt/2]);
            }
        }
        OK(cudaMemcpyToSymbol(cuts,offsets,sizeof(offsets)));
        embed(n,gain,sub);
"""+code[end:]
    change('int active=0,changed=0;', 'int active=0,changed=0,flips=0;')
    change('active+=feat[i*NF+3]>.5f;',
           'active+=feat[i*NF+3]>.5f;flips+=int(feat[i*NF+3]>.5f)!=int(feat[i*NF+1]>.5f);')
    change(r'\"loss\":[",j?",":"",active,changed);',
           r'\"sign_error\":%d,\"loss\":[",j?",":"",active,changed,flips);')
    return code
