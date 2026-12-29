// Forward only. FP32, one matrix resident at a time. No optimizer or parameter writes.
#include <cuda_runtime.h>
#include <cublas_v2.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>

#define CU(x) do { auto err=(x); if (err!=cudaSuccess) { std::fprintf(stderr,"CUDA line %d %s\n",__LINE__,cudaGetErrorString(err)); std::exit(3); } } while(0)
#define BL(x) do { if ((x)!=CUBLAS_STATUS_SUCCESS) { std::fprintf(stderr,"cuBLAS line %d\n",__LINE__); std::exit(4); } } while(0)
static cublasHandle_t context;
struct Buffer {
    float* v;
    size_t n;
    explicit Buffer(size_t count, const float* data=nullptr) : n(count*sizeof(float)) {
        CU(cudaMalloc(&v,n));
        if(data) CU(cudaMemcpy(v,data,n,cudaMemcpyHostToDevice));
    }
    void store(float* dst) { CU(cudaGetLastError()); CU(cudaMemcpy(dst,v,n,cudaMemcpyDeviceToHost)); }
    Buffer(const Buffer&) = delete;
    ~Buffer() { CU(cudaFree(v)); }
};
extern "C" int start() {
    size_t free,total;
    CU(cudaMemGetInfo(&free,&total));
    if(free<512ULL*1024*1024) return -1;
    BL(cublasCreate(&context));
    BL(cublasSetMathMode(context,CUBLAS_PEDANTIC_MATH));
    int version=0;
    BL(cublasGetVersion(context,&version));
    return version;
}
extern "C" void finish() { BL(cublasDestroy(context)); }

__global__ void offset(int n,int d,float* y,const float* b) {
    int j=blockDim.x*blockIdx.x+threadIdx.x;
    if (j<n) y[j]+=b[j%d];
}
extern "C" void linear(int m,int d,int k,const float* x,const float* weight,const float* bias,float* out) {
    Buffer h(m*k,x),w(d*k,weight),b(d,bias),y(m*d);
    const float a=1.f,c=0.f;
    BL(cublasSgemm(context,CUBLAS_OP_T,CUBLAS_OP_N,d,m,k,&a,w.v,k,h.v,k,&c,y.v,d));
    offset<<<(m*d+255)/256,256>>>(m*d,d,y.v,b.v);
    y.store(out);
}

__global__ void norm_vec(int d,float* v) {
    int j=threadIdx.x, start=blockIdx.x*d;
    __shared__ float partial[256];
    float s=0.f;
    for(int k=j;k<d;k+=256) { float a=v[start+k]; s+=a*a; }
    partial[j]=s;
    __syncthreads();
    for(int r=128;r;r/=2) {
        if(j<r) partial[j]+=partial[j+r];
        __syncthreads();
    }
    float den=sqrtf(partial[0]/d+1.e-6f);
    for(int k=j;k<d;k+=256) v[start+k]/=den;
}
extern "C" void norm(int rows,int d,const float* x,float* z) {
    Buffer h(rows*d,x);
    norm_vec<<<rows,256>>>(d,h.v);
    h.store(z);
}

__device__ float clip_prob(float x) { return fminf(1.f,fmaxf(0.f,x)); }
__global__ void evolve(int batch,int ticks,int d,const float* drive,const float* clock,float* value,float* state) {
    int q=blockDim.x*blockIdx.x+threadIdx.x;
    if(q>=batch*d) return;
    float b=.5f,u=.5f;
    int i=(q/d)*ticks*d+(q%d);
    for(int t=0;t<ticks;t++,i+=d) {
        float depth=fmaxf(.825f-drive[i],0.f),z=expf(-depth),g=-expm1f(-depth);
        float call=clip_prob(g*g*((469.f/2474.f)*(2.f+z)+(2944.f/11133.f)*(3.f+2.f*z+z*z))
                        +(640.f/3711.f)*(depth*z*z*z*z-g));
        float put=clip_prob((1.f+3.f*depth)*expf(-3.f*depth));
        float hit=drive[i]<=.825f ? (.625f+.5f*depth)*z*z : 1.f-.375f*expf(2.f*(.825f-drive[i]));
        float dt=.05f+.95f/(1.f+expf(-clock[i]));
        float rate=.5f+hit,steady=.5f/rate,target=(3.f*call+9.f*put+4.f*steady*hit)/16.f;
        float db=expf(-.75f*dt),da=expf(-rate*dt),v=(rate-.75f)*dt;
        float ratio=fabsf(v)<1.e-4f ? 1.f+v*(-.5f+v*(1.f/6.f-v/24.f)) : -expm1f(-v)/v;
        float cross=.1875f*hit*dt*db*ratio;
        float rb=-expm1f(-.75f*dt)*target-cross*steady,ra=-expm1f(-rate*dt)*steady;
        b=db*b+cross*u+rb;
        u=da*u+ra;
        value[i]=6.f*(b-.375f);
    }
    state[q]=b;
    state[q+batch*d]=u;
}
extern "C" void renewal(int batch,int ticks,int d,const float* drive,const float* clock,float* out,float* state) {
    int k=batch*ticks*d;
    Buffer a(k,drive),c(k,clock),values(k),s(2*batch*d);
    evolve<<<(batch*d+255)/256,256>>>(batch,ticks,d,a.v,c.v,values.v,s.v);
    values.store(out);
    s.store(state);
}

__global__ void combine(int n,float* x,const float* y,float scale) {
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i<n) x[i]=scale==0.f ? x[i]/(1.f+expf(-y[i])) : x[i]+scale*y[i];
}
extern "C" void join(int n,float scale,const float* a,const float* b,float* out) {
    Buffer x(n,a),y(n,b);
    combine<<<(n+255)/256,256>>>(n,x.v,y.v,scale);
    x.store(out);
}
