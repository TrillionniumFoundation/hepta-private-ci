// Local test extension. No persistent changes to source checkpoints.
#include "open_engine.c"

// Capture h and r at the final token, before the final RMSNorm.
extern "C" int capture_last(Section *s,int n,const float *embedding,const float *rope,
                            float *target,float *activation,float *residual) {
    if(!activation || !residual) return 10;
    int err=prefill(s,n,embedding,rope,target);
    if(err) return err;
    int d=s->model,m=s->ff,r=s->width;
    const float *g=s->buff+n*(2*d+2*(s->heads+s->kv)*r);
    if(cudaMemcpy(activation,g+(n-1)*m,m*sizeof(float),cudaMemcpyDeviceToHost)!=cudaSuccess)
        return 11;
    if(cudaMemcpy(residual,s->buff+(n-1)*d,d*sizeof(float),cudaMemcpyDeviceToHost)!=cudaSuccess)
        return 12;
    return 0;
}

extern "C" int replace_last_down(Section *s,int rows,int cols,const float *matrix) {
    if(!s || !matrix || rows!=s->model || cols!=s->ff || s->layers<1) return 1;
    float *down=s->weights[PARAMS*(s->layers-1)+8];
    if(!down) return 2;
    return cudaMemcpy(down,matrix,sizeof(float)*rows*cols,cudaMemcpyHostToDevice)==cudaSuccess?0:3;
}
