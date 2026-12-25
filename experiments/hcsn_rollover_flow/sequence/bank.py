"""Constrain 16 physical neurons while retaining trainable input/output connections."""
from sequence.intervene import build as interventions

NAMES = ["low", "osc", "low_residual", "osc_residual"]


def build(code):
    code = interventions(code)
    def change(old, new, times=1):
        nonlocal code
        assert code.count(old)==times, old
        code=code.replace(old,new)
    change('int mode=((run+rep)%2==0?7:12),seed=401+rep*14;',
           'int mode=7+(run+rep)%4,seed=503+rep*14;')
    change('"quote","log_quote","leak_quote","no_call_quote"',
           '"low","osc","low_residual","osc_residual"')
    change("mode!=9&&mode<=12", "mode>=7")
    change('int m=i==14?2:(i==13||j?5:i);','int m=j?5:i;')
    change("m==5||m==12","m==5||m>=9",2)
    change("m==8?s:expm1f(s)","expm1f(s)")
    change("(m==8?1.f:expf(v))","expf(v)")
    change("bool amplifier=m==9||m==11;","""bool amplifier=false;
    bool bank=d%8==0, oscillator=m==8||m==10;
    if(bank){dt=.45f;rho=oscillator?1.f:.6f;}""")
    change("if(m!=9)channels(tab,s,m==10?3:m==11?4:0,k,r,dk,dr);",
           "channels(tab,s,0,k,r,dk,dr);")
    change("if(!amplifier)damp+=dh", "if(bank)return;\n        if(!amplifier)damp+=dh")
    change("rate+=(.15", """if(i%8==0){
                rate+=.45/D;weight+=(mode==8||mode==10?1.:.6)/D;continue;}
            rate+=(.15""")
    # In-place intervention on the trained bank only. Do not change the free coordinates.
    change("if(e==9)rho*=1.25f;", """if(e==9)rho*=1.25f;
    if(e==13&&bank)rho=oscillator?.6f:1.f;""")
    change("if(e>=11){","if(e==11||e==12){")
    change("if(!REV&&e>=11){","if(!REV&&(e==11||e==12)){")
    change("unsigned int tally[12];","unsigned int tally[24];")
    change("atomicAdd(tally+", "atomicAdd(tally+(bank?0:12)+",12)
    change("unsigned int stats[12]={};","unsigned int stats[24]={};")
    change("for(int j=0;j<12;j++)", "for(int j=0;j<24;j++)")
    first=code.index('        double losses[11];')
    last=code.index('        for(int e=11;e<=12;e++){',first)
    return code[:first]+r'''
        for(int e:{0,13}){
            OK(cudaMemcpyToSymbol(edit,&e,sizeof(int)));
            double dev=metric(net,data[1]),avg=0;
            for(int i=2;i<19;i++)avg+=metric(net,data[i])/17;
            printf("%s[%.8f,%.8f]",e?",":"",dev,avg);
        }
        printf("],\"release\":[");
'''+code[last:]
