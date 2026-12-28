// Paired small causal models. One mixer, four trainable 256 x D tables.
// Input files are generated from a public interpreter distribution by cuda_run.py.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#include <cuda_runtime.h>
#include <cublas_v2.h>
#define OK(call) do { auto err=(call); if ((int)err!=0){fprintf(stderr,"line %d code %d\n",__LINE__,(int)err);exit(2);} }while(0)

constexpr int D=128, B=24, T=128, N=B*T, V=256, H=D*N, K=D*V, P=4*K, A=B*T*T;
using U=unsigned char;
using std::vector;
using F=float*;
constexpr int TILE=256;
cublasHandle_t handle;
const char* modes[]={"hx","leak","lif","no_call","no_risk","attn","delay"};
__device__ void channels(F tab,float s,int m,float &k,float &r,float &dk,float &dr){
    float z=(s+.1f+8.f)*256;
    if (!(z>=0&&z<4096)){k=r=dk=dr=nanf("");return;}
    int i=int(z);
    float w=z-i;
    F c=tab+8*i;
    k=c[0]+w*(c[1]+w*(c[2]+w*c[3]));
    dk=256*(c[1]+w*(2*c[2]+3*w*c[3]));
    r=1.5f*(c[4]+w*(c[5]+w*(c[6]+w*c[7])));
    dr=384*(c[5]+w*(2*c[6]+3*w*c[7]));
    if(m==3){k=1;dk=0;}
    if(m==4){r=dr=0;}
}

// The embedding at the current byte has a residual path to the output.
// Histories in x are reset at each 129-byte row. g is the gradient wrt features.
template<bool REV> __global__ void mix(int m,U* x,F p,F tab,F z,F y,F g,F dp){
    int a=blockIdx.x*blockDim.x+threadIdx.x, b=a/D,d=a%D;
    if(b>=B)return;
    float s=0,h=m==4?0:.07494883f,ds=0,dh=0;
    for(int j=0;j<T;j++){
        int t=REV?T-1-j:j, idx=(b*T+t)*D+d;
        U* u=x+b*(T+1)+t;
        int i=*u*D+d,l=t?u[-1]*D+d:0;
        float e=p[i],q=tanhf(e+(t?p[K+l]:0.f)),a0=.55f*q;
        float gate=1.f+tanhf(p[2*K+i]),v=0,du=0,f=0;
        if(REV){v=z[idx];s=t?z[idx-D]:0;f=gate*g[idx];}
        if(m==2){
            if(!REV){s=.8f*s+a0;z[idx]=s;v=float(s>.3f);s-=.3f*v;}
            else{
                float r=1/(1+expf(-6.f*(v-.3f)));
                du=ds+(f-.3f*ds)*6*r*(1-r);ds=.8f*du;v=float(v>.3f);
            }
        }else if(m==1||m==6){
            float a=m==1?.55f:0.f;
            if(!REV){s=a*s+(1-a)*a0;v=z[idx]=s;}
            else{du=(1-a)*(ds+f);ds=a*(ds+f);}
        }else{
            float k,r,dk,dr;
            channels(tab,s,m,k,r,dk,dr);
            if(!REV){
                s+=.45f*(-k*s-r+h+a0);h+=.054f*(r-h);v=z[idx]=s;
            }else{
                float a=ds+f;
                du=.45f*a;
                ds=(1-.45f*(k+s*dk+dr))*a+.054f*dr*dh;
                dh=.45f*a+.946f*dh;
            }
        }
        if(REV){
            du*=.55f*(1-q*q);
            atomicAdd(dp+i,du+g[idx]);
            if(t)atomicAdd(dp+K+l,du);
            atomicAdd(dp+2*K+i,g[idx]*v*gate*(2.f-gate));
        }else y[idx]=e+gate*v;
    }
}
template<bool REV> __global__ void gather(U* x,F p,F v,F q,F k,F gy){
    int i=blockIdx.x*blockDim.x+threadIdx.x,j=i/D;
    int a=x[j+j/T]*D+i%D;
    if(REV){
        atomicAdd(p+a,v[i]+gy[i]);
        atomicAdd(p+K+a,q[i]);
        atomicAdd(p+2*K+a,k[i]);
    }else{v[i]=p[a];q[i]=p[K+a];k[i]=p[2*K+a];}
}
__global__ void residual(F y,F v){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    y[i]+=v[i];
}
template<int L,bool MAX> __device__ float reduce(float a){
    __shared__ float s[L];
    int j=threadIdx.x;
    s[j]=a; __syncthreads();
    for(int k=L/2;k;k/=2){
        if(j<k)s[j]=MAX?fmaxf(s[j],s[j+k]):s[j]+s[j+k];
        __syncthreads();
    }
    float out=s[0]; __syncthreads();
    return out;
}
template<bool REV> __global__ void soft(F s,F g){
    int j=blockIdx.x,t=j%T,k=threadIdx.x,i=j*T+k;
    if(!REV){
        float z=k<=t?s[i]-.0625f*(t-k):-INFINITY;
        float p=expf(z-reduce<T,true>(z));
        s[i]=p/reduce<T,false>(p);
    }else{
        float v=s[i]*g[i];
        g[i]=v-s[i]*reduce<T,false>(v);
    }
}
__global__ void score(U* x,F y,F loss){
    int j=blockIdx.x,k=threadIdx.x,i=j*V+k;
    float z=y[i], mx=reduce<V,true>(z), r=expf(z-mx),den=reduce<V,false>(r);
    bool hit=x[j+j/T+1]==k;
    if(hit)loss[j]=(mx-z)+logf(den);
    y[i]=(r/den-float(hit))/N;
}
__global__ void adam(F p,F g,F m,F v,float a,float b,float lr){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    float d=g[i];
    m[i]=.9f*m[i]+.1f*d; v[i]=.999f*v[i]+.001f*d*d;
    p[i]-=lr*(m[i]*a)/(sqrtf(v[i]*b)+1e-8f);
}
void mm(int x,int y,int z,F u,bool tu,F v,bool tv,F w,float scale=1,int b=1){
    float zero=0;
    OK(cublasSgemmStridedBatched(handle,tu?CUBLAS_OP_T:CUBLAS_OP_N,tv?CUBLAS_OP_T:CUBLAS_OP_N,
         x,y,z,&scale,u,tu?z:x,x*z,v,tv?y:z,y*z,&zero,w,x,x*y,b));
}
size_t bytes=0;
template<class X=float> X* mem(int n){
    X* p;bytes+=sizeof(X)*n;
    OK(cudaMalloc(&p,n*sizeof(X)));return p;
}
struct Model{
    U* x=mem<U>(B*(T+1));
    F p=mem(P),g=mem(P),m=mem(P),v=mem(P),y=mem(H),gy=mem(H),w=mem(V*N),loss=mem(N);
    F z=nullptr,Q=nullptr,R=nullptr,S=nullptr,ds=nullptr,dv=nullptr,dq=nullptr,dk=nullptr;
    F tab;
    int mode;
    Model(int i,F table):tab(table),mode(i){
        z=mem(H);
        if(i==5){Q=mem(H);R=mem(H);S=mem(A);ds=mem(A);dv=mem(H);dq=mem(H);dk=mem(H);}
    }
    ~Model(){
        OK(cudaFree(x));
        for(F a:{p,g,m,v,y,gy,w,loss,z,Q,R,S,ds,dv,dq,dk})if(a)OK(cudaFree(a));
    }
    void compute(bool train){
        float a=1/sqrtf(D);
        if(mode==5){
            gather<false><<<H/TILE,TILE>>>(x,p,z,Q,R,gy);
            mm(T,T,D,R,true,Q,false,S,a,B);
            soft<false><<<N,T>>>(S,ds);
            mm(D,T,T,z,false,S,false,y,1,B);
            residual<<<H/TILE,TILE>>>(y,z);
        }else mix<false><<<D*B/TILE,TILE>>>(mode,x,p,tab,z,y,gy,g);
        mm(V,N,D,p+3*K,true,y,false,w);
        score<<<N,V>>>(x,w,loss);
        if(!train)return;
        mm(D,N,V,p+3*K,false,w,false,gy);
        mm(D,V,N,y,false,w,true,g+3*K);
        OK(cudaMemset(g,0,3*K*sizeof(float)));
        if(mode==5){
            mm(T,T,D,z,true,gy,false,ds,1,B);
            mm(D,T,T,gy,false,S,true,dv,1,B);
            soft<true><<<N,T>>>(S,ds);
            mm(D,T,T,R,false,ds,false,dq,a,B);
            mm(D,T,T,Q,false,ds,true,dk,a,B);
            gather<true><<<H/TILE,TILE>>>(x,g,dv,dq,dk,gy);
        }else mix<true><<<D*B/TILE,TILE>>>(mode,x,p,tab,z,y,gy,g);
        OK(cudaGetLastError());
    }
    void init(vector<float>& vals){
        OK(cudaMemcpy(p,vals.data(),4*P,cudaMemcpyHostToDevice));
        OK(cudaMemset(m,0,4*P));OK(cudaMemset(v,0,4*P));
    }
    double eval(){
        compute(false);
        float a[N];OK(cudaMemcpy(a,loss,sizeof(a),cudaMemcpyDeviceToHost));
        double sum=0;
        for(float z:a)sum+=z;
        if(!std::isfinite(sum))exit(5);
        return sum/N;
    }
};
void send(Model& net, const U* data){
    OK(cudaMemcpy(net.x,data,B*(T+1),cudaMemcpyHostToDevice));
}
double metric(Model& net,vector<U>& split){
    double sum=0;
    const int n=split.size()/(B*(T+1));
    for(int i=0;i<n;i++){send(net,&split[i*B*(T+1)]);sum+=net.eval();}
    return sum/n/log(2.);
}
// Numerical directional derivative of the whole batch mean loss.
// Separate blocks so a residual or output gradient cannot mask a missing update.
void check(Model& net, vector<float>& init){
    net.init(init);net.compute(true);
    vector<float> g(P);
    OK(cudaMemcpy(g.data(),net.g,P*4,cudaMemcpyDeviceToHost));
    std::mt19937 rng(111);
    printf("{\"test\":\"gradient\",\"mode\":\"%s\",\"checks\":[",modes[net.mode]);
    for(int j=0;j<4;j++){
        auto plus=init,minus=init;
        double dp=0;
        for(int i=K*j;i<K*(j+1);i++){
            float d=(rng()&1)?.006f:-.006f;
            plus[i]+=d;minus[i]-=d;
            dp+=g[i]*double(plus[i]-minus[i]);
        }
        net.init(plus);double a=net.eval();
        net.init(minus);double b=net.eval();
        printf("%s[%.9g,%.9g]",j?",":"",dp,a-b);
        if(!std::isfinite(dp)||fabs(dp-(a-b))>1.e-6+fabs(dp)*.01)exit(4);
    }
    printf("]}\n");fflush(stdout);
}
int main(int argc,char**argv){
    if(argc!=5)return 6;
    int steps=atoi(argv[1]),count=atoi(argv[2]),start=atoi(argv[3]),end=atoi(argv[4]);
    if(steps<4||steps%4||count<1||start<0||start>=end||end>7)return 6;
    cudaDeviceProp props;
    OK(cudaGetDeviceProperties(&props,0));
    float htab[4096*8];
    if(fread(htab,sizeof(htab),1,stdin)!=1)return 6;
    vector<U> data[3];
    for(auto& split:data){
        int n;if(fread(&n,4,1,stdin)!=1||n<B||n>100000)return 6;
        split.resize(n*(T+1));
        if(fread(split.data(),split.size(),1,stdin)!=1)return 6;
    }
    OK(cublasCreate(&handle));
    OK(cublasSetMathMode(handle,CUBLAS_PEDANTIC_MATH));
    printf("{\"device\":\"%s\",\"steps\":%d,\"width\":%d,\"parameters\":%d,\"train_rows\":%zu,\"dev_rows\":%zu,\"test_rows\":%zu}\n",
           props.name,steps,D,P,data[0].size()/(T+1),data[1].size()/(T+1)/B*B,data[2].size()/(T+1)/B*B);
    F tab=mem(4096*8);
    OK(cudaMemcpy(tab,htab,sizeof(htab),cudaMemcpyHostToDevice));
    // Rotating order to reduce the effect of thermal or background drift.
    for(int rep=0;rep<count;rep++)for(int run=0;run<end-start;run++){
        int mode=start+(run+rep*3)%(end-start),seed=17+rep*14;
        std::mt19937 rng(seed);
        std::normal_distribution<float> init(0,.07);
        vector<float> params(P),best(P);
        for(float& p:params)p=init(rng);
        bytes=(mode==0||mode==3||mode==4)?sizeof(htab):0;
        Model net(mode,tab);
        send(net,data[0].data());
        if(rep==0&&mode!=2)check(net,params);
        net.init(params);
        for(int i=0;i<6;i++)net.compute(true);
        OK(cudaDeviceSynchronize());
        vector<U> row(B*(T+1));
        std::uniform_int_distribution<int> select(0,data[0].size()/(T+1)-1);
        double elapsed=0,low=1e6;
        int beststep=0;
        cudaEvent_t a,b;OK(cudaEventCreate(&a));OK(cudaEventCreate(&b));
        printf("{\"mode\":\"%s\",\"seed\":%d,\"bytes\":%zu,\"dev_bpb\":[",modes[mode],seed,bytes);
        for(int step=1;step<=steps;step++){
            if((step-1)%(steps/4)==0)OK(cudaEventRecord(a));
            for(int j=0;j<B;j++){
                U* u=data[0].data()+select(rng)*(T+1);
                std::copy(u,u+T+1,&row[j*(T+1)]);
            }
            send(net,row.data());
            net.compute(true);
            float lr=.012f*std::min(1.f,step/20.f);
            adam<<<P/TILE,TILE>>>(net.p,net.g,net.m,net.v,1.f/(1-pow(.9,step)),1.f/(1-pow(.999,step)),lr);
            if(step%(steps/4)==0){
                OK(cudaEventRecord(b));OK(cudaEventSynchronize(b));
                float dt;OK(cudaEventElapsedTime(&dt,a,b));elapsed+=dt;
                double dev=metric(net,data[1]);
                printf("%s%.7f",step>steps/4?",":"",dev);
                if(dev<low){
                    low=dev;beststep=step;
                    OK(cudaMemcpy(best.data(),net.p,P*4,cudaMemcpyDeviceToHost));
                }
            }
        }
        net.init(best);
        auto test=metric(net,data[2]);
        printf("],\"at\":%d,\"test_bpb\":%.7f,\"ms\":%.4f}\n",beststep,test,elapsed);
        fflush(stdout);
        OK(cudaEventDestroy(a));OK(cudaEventDestroy(b));
    }
    OK(cudaFree(tab));OK(cublasDestroy(handle));
}
