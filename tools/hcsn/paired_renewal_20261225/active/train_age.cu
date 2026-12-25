// Append to age_kernel.cu. One training workspace, cuBLAS, single default stream.
#include <cublas_v2.h>
#include <cstdint>
#include <vector>

constexpr int V=128,T=64,BX=16,R=BX*T;
constexpr int OA=V*W, BA=OA+W*W;
constexpr int OB=BA+W, BB=OB+2*W*W;
constexpr int OH=BB+W, BH=OH+V*2*W, P=BH+V;
static_assert(P==25568);
#define BLAS(x) do { auto e=(x); if(e!=CUBLAS_STATUS_SUCCESS) return 10000+int(e); } while(0)
#define TRY(x) do { int s=(x); if(s) return s; } while(0)
#define LAST SAFE(cudaGetLastError())

__global__ void gather(const uint8_t* text,const int* starts,int row,const float*w,float*h,int* ids) {
    int pos=blockIdx.x, ch=threadIdx.x;
    int idx=row<0?starts[pos/T]+pos%T:row+pos;
    int sym=text[idx];
    h[pos*W+ch]=w[sym*W+ch];
    if(!ch){ids[pos]=sym; ids[R+pos]=text[idx+1];}
}
__global__ void assign_bias(float*y,const float*b,int width) {
    int i=threadIdx.x;
    y[blockIdx.x*width+i]+=b[i];
}
__global__ void sum_bias(float*db,const float*dy,int width) {
    int i=threadIdx.x;
    float s=0;
    for(int r=0;r<R;r++)s+=dy[r*width+i];
    db[i]=s;
}
__global__ void embed_grad(const int* ids,const float*g,float*dw) {
    int i=threadIdx.x,r=blockIdx.x;
    atomicAdd(dw+ids[r]*W+i,g[r*W+i]);
}
__global__ void softmax_ce(const float*y,const int*ids,float*dy,float*loss,int*answers) {
    int r=blockIdx.x,j=threadIdx.x;
    __shared__ float values[V];
    float z=y[r*V+j];
    values[j]=z;
    __syncthreads();
    for(int h=V/2;h;h/=2){
        if(j<h)values[j]=fmaxf(values[j],values[j+h]);
        __syncthreads();
    }
    float top=values[0];
    float v=expf(z-top);
    __syncthreads();
    values[j]=v;
    __syncthreads();
    for(int h=V/2;h;h/=2){
        if(j<h)values[j]+=values[j+h];
        __syncthreads();
    }
    int label=ids[R+r];
    float s=values[0];
    dy[r*V+j]=(v/s-float(j==label))/R;
    if(!j){
        loss[r]=logf(s)+top-y[r*V+label];
        int best=0;
        for(int k=1;k<V;k++) if(y[r*V+k]>y[r*V+best])best=k;
        answers[r]=best;
    }
}

__global__ void adamw(float*w,const float*g,float*m,float*q,const float*norm,
                      float rate,float root) {
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=P)return;
    float d=g[i]*fminf(1.f,1.f/(norm[0]+1.e-6f));
    float a=m[i]+.1f*(d-m[i]);
    float b=.999f*q[i]+.001f*d*d;
    m[i]=a; q[i]=b;
    w[i]=(1.f-.003f*.01f)*w[i]-rate*a/(sqrtf(b)/root+1.e-8f);
}

struct Trainer {
    cublasHandle_t handle=nullptr;
    uint8_t* text=nullptr;
    int *idx=nullptr,*ids=nullptr,*guess=nullptr;
    float *space=nullptr,*w,*grad,*m,*q,*norm,*tab,*embed,*dembed,*logits,*dlogits,*loss;
    struct Layer {float *drive,*tape,*y,*dy,*dx;} a,b;
    ~Trainer(){
        if(handle)cublasDestroy(handle);
        if(text)cudaFree(text);
        if(idx)cudaFree(idx);
        if(space)cudaFree(space);
    }
    int init(const uint8_t *chars,const float* table){
        SAFE(cudaMalloc(&text,327683));
        SAFE(cudaMalloc(&idx,sizeof(int)*(BX+3*R)));
        ids=idx+BX;guess=ids+2*R;
        constexpr size_t count=4*P+1+480+R*(2*V+1+2*W+18*W);
        SAFE(cudaMalloc(&space,sizeof(float)*count));
        float *p=space;
        auto take=[&](int n){float* v=p; p+=n; return v;};
        w=take(P);grad=take(P);m=take(P);q=take(P);norm=take(1);
        tab=take(480);embed=take(R*W);dembed=take(R*W);
        logits=take(R*V);dlogits=take(R*V);loss=take(R);
        for(Layer* k:{&a,&b}){
            k->drive=take(R*W); k->tape=take(3*R*W);k->y=take(2*R*W);
            k->dy=take(2*R*W);k->dx=take(R*W);
        }
        if(p!=space+count)return -111;
        SAFE(cudaMemcpy(text,chars,327683,cudaMemcpyHostToDevice));
        SAFE(cudaMemcpy(tab,table,480*sizeof(float),cudaMemcpyHostToDevice));
        BLAS(cublasCreate(&handle));
        BLAS(cublasSetMathMode(handle,CUBLAS_PEDANTIC_MATH));
        return 0;
    }

    int proj(const float*x,int d,int h,int offset,int bias,float*y) {
        float alpha=1,beta=0;
        BLAS(cublasSgemm(handle,CUBLAS_OP_T,CUBLAS_OP_N,h,R,d,&alpha,w+offset,d,x,d,&beta,y,h));
        assign_bias<<<R,h>>>(y,w+bias,h);
        LAST;
        return 0;
    }
    int back(const float*x,int d,int h,int offset,int bias,const float*dy,float*dx) {
        float alpha=1,beta=0;
        BLAS(cublasSgemm(handle,CUBLAS_OP_N,CUBLAS_OP_T,d,h,R,&alpha,x,d,dy,h,&beta,grad+offset,d));
        BLAS(cublasSgemm(handle,CUBLAS_OP_N,CUBLAS_OP_N,d,R,h,&alpha,w+offset,d,dy,h,&beta,dx,d));
        sum_bias<<<1,h>>>(grad+bias,dy,h);
        LAST;
        return 0;
    }
    int evaluate(int start){
        gather<<<R,W>>>(text,idx,start,w,embed,ids);
        LAST;
        TRY(proj(embed,W,W,OA,BA,a.drive));
        forward<<<BX*W/128,128>>>(BX*W,T,a.drive,tab,a.y,a.tape);
        LAST;
        TRY(proj(a.y,2*W,W,OB,BB,b.drive));
        forward<<<BX*W/128,128>>>(BX*W,T,b.drive,tab,b.y,b.tape);
        LAST;
        TRY(proj(b.y,2*W,V,OH,BH,logits));
        softmax_ce<<<R,V>>>(logits,ids,dlogits,loss,guess);
        LAST;
        return 0;
    }
    int reverse(){
        SAFE(cudaMemset(grad,0,OA*sizeof(float)));
        TRY(back(b.y,2*W,V,OH,BH,dlogits,b.dy));
        backward<<<BX*W/128,128>>>(BX*W,T,b.dy,b.tape,b.dx);
        LAST;
        TRY(back(a.y,2*W,W,OB,BB,b.dx,a.dy));
        backward<<<BX*W/128,128>>>(BX*W,T,a.dy,a.tape,a.dx);
        LAST;
        TRY(back(embed,W,W,OA,BA,a.dx,dembed));
        embed_grad<<<R,W>>>(ids,dembed,grad);
        LAST;
        BLAS(cublasSetPointerMode(handle,CUBLAS_POINTER_MODE_DEVICE));
        BLAS(cublasSnrm2(handle,P,grad,1,norm));
        BLAS(cublasSetPointerMode(handle,CUBLAS_POINTER_MODE_HOST));
        return 0;
    }
};
#include <chrono>
using Wall=std::chrono::steady_clock;
static inline double now(){return std::chrono::duration<double>(Wall::now().time_since_epoch()).count();}

static int read_split(Trainer& work,int offset,int *answer,double *metrics) {
    std::vector<float> loss(R);
    double ce=0;
    for(int j=0;j<32768;j+=R){
        TRY(work.evaluate(offset+j));
        SAFE(cudaMemcpy(loss.data(),work.loss,sizeof(float)*R,cudaMemcpyDeviceToHost));
        SAFE(cudaMemcpy(answer+j,work.guess,sizeof(int)*R,cudaMemcpyDeviceToHost));
        for(float z:loss)ce+=z;
    }
    metrics[0]=ce/(32768*log(2.0));
    return 0;
}

// diag: first 10 doubles for time/loss, followed by six [iteration,bpb,elapsed] triples.
// audit: first batch logits then raw weights' gradients and updated parameters.
extern "C" int fit(const uint8_t* chars,const float* table,const float* init,const int* starts,
                   float* audit,float* selected,double* diag,int *answer){
    const double origin=now();
    for(int i=0;i<327683;i++)if(chars[i]>127)return -10;
    for(int i=0;i<300*BX;i++)if(starts[i]<0||starts[i]>=262145-64)return -11;
    Trainer work;
    TRY(work.init(chars,table));
    SAFE(cudaMemcpy(work.w,init,sizeof(float)*P,cudaMemcpyHostToDevice));
    SAFE(cudaMemset(work.m,0,2*P*sizeof(float)));
    SAFE(cudaDeviceSynchronize());
    double start=now(), validation=0., warm=0.;
    double best=1e30;
    int at=0;
    std::vector<int> pending(32768);
    for(int i=1;i<=300;i++) {
        SAFE(cudaMemcpy(work.idx,starts+(i-1)*BX,BX*sizeof(int),cudaMemcpyHostToDevice));
        TRY(work.evaluate(-1));
        TRY(work.reverse());
        float rate=float(.003/(1.-pow(.9,i))),root=float(sqrt(1.-pow(.999,i)));
        adamw<<<(P+255)/256,256>>>(work.w,work.grad,work.m,work.q,work.norm,rate,root);
        LAST;
        if(i==1) {
            std::vector<float> loss(R);
            float len;
            SAFE(cudaMemcpy(audit,work.logits,R*V*sizeof(float),cudaMemcpyDeviceToHost));
            SAFE(cudaMemcpy(audit+R*V,work.grad,P*sizeof(float),cudaMemcpyDeviceToHost));
            SAFE(cudaMemcpy(audit+R*V+P,work.w,P*sizeof(float),cudaMemcpyDeviceToHost));
            SAFE(cudaMemcpy(loss.data(),work.loss,sizeof(float)*R,cudaMemcpyDeviceToHost));
            SAFE(cudaMemcpy(&len,work.norm,sizeof(float),cudaMemcpyDeviceToHost));
            double s=0;
            for(float z:loss)s+=z;
            diag[0]=s/R;diag[1]=len;
            warm=now()-start;
        }
        if(i%50==0) {
            SAFE(cudaDeviceSynchronize());
            double a=now();
            double* p=diag+10+(i/50-1)*3;
            p[0]=i;
            TRY(read_split(work,262145,pending.data(),p+1));
            if(!std::isfinite(p[1]))return -12;
            if(p[1]<best) {
                best=p[1];at=i;
                SAFE(cudaMemcpy(selected,work.w,P*sizeof(float),cudaMemcpyDeviceToHost));
            }
            p[2]=now()-start;
            validation+=now()-a;
        }
    }
    if(!at)return -13;
    SAFE(cudaMemcpy(work.w,selected,P*sizeof(float),cudaMemcpyHostToDevice));
    double end=now();
    diag[2]=start-origin;diag[3]=warm;diag[4]=validation;
    diag[5]=end-start;diag[6]=at;
    TRY(read_split(work,262145,answer,diag+7));
    TRY(read_split(work,294914,answer+32768,diag+8));
    diag[9]=now()-end;
    if(fabs(diag[7]-best)>1.e-6)return -14;
    return 0;
}
