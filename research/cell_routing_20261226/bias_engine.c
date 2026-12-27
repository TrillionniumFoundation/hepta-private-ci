// Build with nvcc -x cu. Reuse the pinned decoder and keep biases in a distinct read-only block.
#include "open_engine.c"

namespace {
struct Offsets {
    Section *model;
    float *b;
};

__global__ void shift(float *v,const float *b,int d) {
    v+=blockIdx.x*d;
    for(int j=threadIdx.x;j<d;j+=blockDim.x) v[j]+=b[j];
}
}

extern "C" Offsets *offsets(Section *s,const float *values,int count) {
    if(!s || !values || s->norm_qk || count!=s->layers*(s->heads+2*s->kv)*s->width)
        return nullptr;
    Offsets *o=new(std::nothrow) Offsets{s,nullptr};
    if(!o) return nullptr;
    if(cudaMalloc(&o->b,sizeof(float)*count)!=cudaSuccess ||
       cudaMemcpy(o->b,values,sizeof(float)*count,cudaMemcpyHostToDevice)!=cudaSuccess) {
        if(o->b) cudaFree(o->b);
        delete o;
        return nullptr;
    }
    return o;
}

extern "C" void free_offsets(Offsets *o) {
    if(!o) return;
    cudaFree(o->b);
    delete o;
}

extern "C" int with_offsets(Offsets *o,int n,const float *embedding,const float *rope,float *target) {
    if(!o || !o->b || !o->model || !embedding || !rope || !target || n<1 || n>LIMIT) return 1;
    Section *s=o->model;
    if(s->norm_qk) return 2;
    for(int idx=0;idx<=s->layers*PARAMS;idx++)
        if(idx%PARAMS<9 && !s->weights[idx]) return 2;
    const int d=s->model,r=s->width,m=s->ff,h=s->heads,b=s->kv,qd=h*r,kd=b*r;
    float *x=s->buff,*z=x+n*d,*q=z+n*d,*k=q+n*qd,*v=k+n*kd;
    float *mix=v+n*kd,*gate=mix+n*qd,*up=gate+n*m,*angles=up+n*m;
    if(cudaMemcpy(x,embedding,n*d*sizeof(float),cudaMemcpyHostToDevice)!=cudaSuccess ||
       cudaMemcpy(angles,rope,n*r*sizeof(float),cudaMemcpyHostToDevice)!=cudaSuccess) return 3;
    for(int layer=0;layer<s->layers;layer++) {
        float **w=s->weights+layer*PARAMS;
        norm<<<n,BLOCK>>>(x,w[0],z,d,s->eps);
        if(!project(s,q,z,w[1],n,d,qd) || !project(s,k,z,w[2],n,d,kd) ||
           !project(s,v,z,w[3],n,d,kd)) return 4;
        const float *delta=o->b+layer*(qd+2*kd);
        shift<<<n,BLOCK>>>(q,delta,qd);
        shift<<<n,BLOCK>>>(k,delta+qd,kd);
        shift<<<n,BLOCK>>>(v,delta+qd+kd,kd);
        rotate<<<n*h,BLOCK>>>(q,nullptr,angles,h,r,s->eps);
        rotate<<<n*b,BLOCK>>>(k,nullptr,angles,b,r,s->eps);
        attend<<<n*h,BLOCK>>>(q,k,v,mix,h,b,r);
        if(!project(s,x,mix,w[4],n,qd,d,true)) return 5;
        norm<<<n,BLOCK>>>(x,w[5],z,d,s->eps);
        if(!project(s,gate,z,w[6],n,d,m) || !project(s,up,z,w[7],n,d,m)) return 6;
        swiglu<<<(n*m+255)/256,256>>>(gate,up,n*m);
        if(!project(s,x,gate,w[8],n,m,d,true)) return 7;
        if(cudaPeekAtLastError()!=cudaSuccess) return 8;
    }
    norm<<<n,BLOCK>>>(x,s->weights[s->layers*PARAMS],z,d,s->eps);
    return cudaMemcpy(target,z,n*d*sizeof(float),cudaMemcpyDeviceToHost)==cudaSuccess?0:9;
}
