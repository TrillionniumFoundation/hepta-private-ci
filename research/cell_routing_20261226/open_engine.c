// Build as CUDA C++ with nvcc -x cu. Local dense prefill, one causal sequence.
// All in-memory weights and activations are float32. No token generation, network or file access.
#include <cuda_runtime.h>
#include <cublas_v2.h>
#include <cmath>
#include <cstddef>
#include <new>

constexpr int LIMIT=512;
constexpr int BLOCK=128;
constexpr int PARAMS=11;
constexpr int MAX_LAYERS=40;

struct Section {
    int model,heads,kv,width,ff,layers,norm_qk;
    float eps;
    cublasHandle_t handle;
    float *weights[MAX_LAYERS*PARAMS+1];
    float *buff;
};

__device__ float sum_warp(float a) {
    for(int gap=16;gap;gap/=2) a+=__shfl_down_sync(0xffffffff,a,gap);
    return a;
}

__device__ float sum_block(float x,float *partials) {
    const int j=threadIdx.x;
    x=sum_warp(x);
    if(j%32==0) partials[j/32]=x;
    __syncthreads();
    if(j==0) partials[0]=partials[0]+partials[1]+partials[2]+partials[3];
    __syncthreads();
    return partials[0];
}

__global__ void norm(const float *in,const float *scale,float *out,int d,float eps) {
    __shared__ float partial[4];
    const int offset=blockIdx.x*d;
    float t=0;
    for(int j=threadIdx.x;j<d;j+=BLOCK) {
        const float v=in[offset+j];
        t+=v*v;
    }
    const float gain=rsqrtf(sum_block(t,partial)/d+eps);
    for(int j=threadIdx.x;j<d;j+=BLOCK) out[offset+j]=in[offset+j]*gain*scale[j];
}

__global__ void rotate(float *x,const float *scale,const float *table,
                       int heads,int width,float eps) {
    __shared__ float partial[4];
    int j=threadIdx.x, base=blockIdx.x*width, t=blockIdx.x/heads;
    if(scale) {
        float v=j<width?x[base+j]:0.f;
        float gain=rsqrtf(sum_block(v*v,partial)/width+eps);
        if(j<width) x[base+j]=v*gain*scale[j];
        __syncthreads();
    }
    if(j<width/2) {
        float a=x[base+j], b=x[base+j+width/2];
        float co=table[t*width+j],si=table[t*width+j+width/2];
        x[base+j]=a*co-b*si;
        x[base+j+width/2]=b*co+a*si;
    }
}

__global__ void attend(const float *q,const float *k,const float *v,float *out,
                       int heads,int kv,int width) {
    const int pos=blockIdx.x/heads, h=blockIdx.x%heads;
    const int j=threadIdx.x, lane=j%32;
    const int base=blockIdx.x*width, group=h/(heads/kv);
    __shared__ float weights[LIMIT],partial[4],inv,peak;
    for(int t=j/32;t<=pos;t+=4) {
        float s=0;
        const int origin=(t*kv+group)*width;
        for(int m=lane;m<width;m+=32) s+=q[base+m]*k[origin+m];
        s=sum_warp(s);
        if(!lane) weights[t]=s*rsqrtf((float)width);
    }
    __syncthreads();
    if(!j) {
        float m=weights[0];
        for(int t=1;t<=pos;t++) m=fmaxf(m,weights[t]);
        peak=m;
    }
    __syncthreads();
    float acc=0;
    for(int t=j;t<=pos;t+=BLOCK) {
        float a=expf(weights[t]-peak);
        weights[t]=a;
        acc+=a;
    }
    float den=sum_block(acc,partial);
    if(!j) inv=1.f/den;
    __syncthreads();
    if(j<width) {
        float sum=0;
        for(int i=0;i<=pos;i++) sum+=weights[i]*v[(i*kv+group)*width+j];
        out[base+j]=sum*inv;
    }
}

__global__ void swiglu(float *gate,const float *up,int count) {
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i<count) {
        float a=gate[i];
        gate[i]=(a/(1.f+expf(-a)))*up[i];
    }
}

static bool project(Section *s,float *out,const float *x,const float *w,
                    int count,int source,int target,bool add=false) {
    const float one=1, beta=add?1.f:0.f;
    return cublasSgemm(s->handle,CUBLAS_OP_T,CUBLAS_OP_N,target,count,source,
                       &one,w,source,x,source,&beta,out,target)==CUBLAS_STATUS_SUCCESS;
}

extern "C" void release(Section *s) {
    if(!s) return;
    for(float *w:s->weights) if(w) cudaFree(w);
    if(s->buff) cudaFree(s->buff);
    if(s->handle) cublasDestroy(s->handle);
    delete s;
}

extern "C" Section *create_model(int d,int heads,int kv,int width,int ff,int layers,int norm_qk,float eps) {
    if(d<1 || d>2048 || heads<1 || heads>32 || kv<=0 || heads%kv ||
       width<2 || width>128 || width%2 || ff<1 || ff>8192 || layers<1 ||
       layers>MAX_LAYERS || (norm_qk!=0 && norm_qk!=1) || !(eps>0.f && eps<1.f)) return nullptr;
    Section *s=new(std::nothrow) Section{};
    if(!s) return nullptr;
    s->model=d; s->heads=heads; s->kv=kv; s->width=width; s->ff=ff;
    s->layers=layers; s->eps=eps; s->norm_qk=norm_qk;
    const size_t count=2*d+2*heads*width+2*kv*width+2*ff+width;
    if(cublasCreate(&s->handle)!=CUBLAS_STATUS_SUCCESS ||
       cublasSetMathMode(s->handle,CUBLAS_PEDANTIC_MATH)!=CUBLAS_STATUS_SUCCESS ||
       cudaMalloc(&s->buff,LIMIT*count*sizeof(float))!=cudaSuccess) {
        release(s);
        return nullptr;
    }
    return s;
}

// Per layer: input norm, Q, K, V, O, post norm, gate, up, down, optional Q and K scales.
extern "C" int upload(Section *s,int index,const float *in,int count) {
    if(!s || !in || index<0 || index>s->layers*PARAMS || s->weights[index]) return 1;
    int d=s->model,q=s->heads*s->width,k=s->kv*s->width,m=s->ff;
    int shape[PARAMS]={d,q*d,k*d,k*d,d*q,d,m*d,m*d,d*m,
                       s->norm_qk*s->width,s->norm_qk*s->width};
    if(count<1 || count!=shape[index%PARAMS]) return 2;
    if(cudaMalloc(s->weights+index,sizeof(float)*count)!=cudaSuccess) return 3;
    if(cudaMemcpy(s->weights[index],in,sizeof(float)*count,cudaMemcpyHostToDevice)!=cudaSuccess) {
        cudaFree(s->weights[index]);
        s->weights[index]=nullptr;
        return 4;
    }
    return 0;
}

extern "C" int prefill(Section *s,int n,const float *embedding,const float *rope,float *target) {
    if(!s || !embedding || !rope || !target || n<1 || n>LIMIT) return 1;
    for(int idx=0;idx<=s->layers*PARAMS;idx++)
        if((idx%PARAMS<9 || s->norm_qk) && !s->weights[idx]) return 2;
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
        rotate<<<n*h,BLOCK>>>(q,w[9],angles,h,r,s->eps);
        rotate<<<n*b,BLOCK>>>(k,w[10],angles,b,r,s->eps);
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
