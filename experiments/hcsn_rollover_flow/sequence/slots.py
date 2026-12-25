"""A clocked snapshot stores the last observed normalized quote in its own two-state cell."""
def prepare(code):
    def change(a,b):
        nonlocal code
        assert code.count(a)==1,a
        code=code.replace(a,b)
    change("seed=709+rep*14","seed=811+rep*14")
    change("__constant__ float cuts[16];","__constant__ float cuts[16];\n__constant__ int sample_time;")
    change("if(j<T){\n            int g=a[j]", "if(j<=sample_time){\n            int g=a[j]")
    change("if(j==T-1){\n            q=expm1f(s);", "if(j==sample_time){\n            q=expm1f(s);")
    # To avoid mixing clocks, always integrate the remaining input interval in unit steps.
    change("}else {dt/=sub;ep/=sub;}", "}else if(j>=T){dt/=sub;ep/=sub;}")
    change("for(int j=0;j<5;j++){\n        int sub=j==4?4:1;\n        float gain=j==0?0:j==2?8:64;\n        if(j==2){",
           """for(int j=0;j<9;j++){
        int loc=j/3,variant=j%3;
        int stop=loc==0?127:loc==1?112:0;
        OK(cudaMemcpyToSymbol(sample_time,&stop,sizeof(stop)));
        int sub=variant==2?4:1;
        float gain=variant==0?0:64;
        if(variant==1){""")
    change("for(int t=0;t<3;t++){", "for(int t=loc;t<=loc;t++){")
    change('printf("%s[",t?",":"");','printf("[");')
    return code
