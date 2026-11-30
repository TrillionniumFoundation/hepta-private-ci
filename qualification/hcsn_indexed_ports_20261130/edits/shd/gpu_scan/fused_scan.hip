#include <hip/hip_runtime.h>
#include <stdint.h>

// One native 32-lane wave handles one cochlear batch-band. Six lanes hold a live-state component.
template<typename T> __global__ void state_forward(const T* kernels,T* out,int steps){
    int bc=blockIdx.x, lane=threadIdx.x;T s=lane==2?T(1):T(0);
    for(int t=0;t<steps;++t){
        const T* k=kernels+(int64_t(bc)*steps+t)*36;
        T next=0;
        #pragma unroll
        for(int i=0;i<6;++i){T src=__shfl(s,i,32);if(lane<6)next+=src*k[i*6+lane];}
        s=next;if(lane<6)out[(int64_t(bc)*steps+t)*6+lane]=s;
    }
}
template<typename T> __global__ void state_backward(const T* kernels,const T* states,const T* upstream,T* grad,int steps){
    int bc=blockIdx.x,lane=threadIdx.x;T adj=0;
    for(int t=steps-1;t>=0;--t){
        int64_t i0=(int64_t(bc)*steps+t);
        const T* k=kernels+i0*36;T* d=grad+i0*36;
        if(lane<6)adj+=upstream[i0*6+lane];
        T prev=0;
        #pragma unroll
        for(int i=0;i<6;++i){
            T aa=__shfl(adj,i,32);
            if(lane<6){T ss=t?states[(i0-1)*6+i]:T(i==2);d[i*6+lane]=ss*adj;prev+=k[lane*6+i]*aa;}
        }
        adj=prev;
    }
}
extern "C" int scan_fwd(const void* input,void* output,int batch_bands,int ticks,int is_double,void* stream){
    if(is_double)hipLaunchKernelGGL((state_forward<double>),dim3(batch_bands),dim3(32),0,(hipStream_t)stream,(const double*)input,(double*)output,ticks);
    else hipLaunchKernelGGL((state_forward<float>),dim3(batch_bands),dim3(32),0,(hipStream_t)stream,(const float*)input,(float*)output,ticks);
    return static_cast<int>(hipGetLastError());
}
extern "C" int scan_bwd(const void* input,const void* states,const void* up,void* grad,int batch_bands,int ticks,int is_double,void* stream){
    if(is_double)hipLaunchKernelGGL((state_backward<double>),dim3(batch_bands),dim3(32),0,(hipStream_t)stream,(const double*)input,(const double*)states,(const double*)up,(double*)grad,ticks);
    else hipLaunchKernelGGL((state_backward<float>),dim3(batch_bands),dim3(32),0,(hipStream_t)stream,(const float*)input,(const float*)states,(const float*)up,(float*)grad,ticks);
    return static_cast<int>(hipGetLastError());
}
