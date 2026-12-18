#include <algorithm>
#include <cstdint>
#include <array>
#include <cmath>
#include <unordered_map>
#include <numeric>
#include <chrono>
using u8=uint8_t;
using u64=uint64_t;
using Key=uint32_t;
using Clock=std::chrono::steady_clock;
struct Count{Key n=0,k=0;};
static int bin(u8 x) {
 if(x==' ')return 0;
 if(x=='\n'||x=='\r')return 1;
 if(('a'<=x&&x<='z')||('A'<=x&&x<='Z'))return 2;
 if(x>='0'&&x<='9')return 3;
 if(x>32&&x<127)return 4;
 return 5;
}
static u64 context(u64 mem,int k){
 return (u64(1)<<(8*k)) | (mem&((u64(1)<<(8*k))-1));
}
// One history for the dictionary. Independent 64-target windows at inference.
extern "C" void data(const u8* raw,int length,const u8* query,int count,double* scores,u8* bucket,double* info){
 std::unordered_map<u64,Count> C;
 std::unordered_map<u64,Key> W;
 Key uni[256]={};
 auto start=Clock::now();
 u64 p=0;
 for(int i=0;i<length;++i){
   u8 b=raw[i];
   ++uni[b];
   for(int k=1;k<=std::min(i,4);++k){
     u64 c=context(p,k);
     auto& z=C[c]; z.n++;
     if(W[(c<<8)|b]++==0)z.k++;
   }
   p=(p<<8)|b;
 }
 info[0]=C.size();info[1]=W.size();
 info[2]=std::chrono::duration<double>(Clock::now()-start).count();
 for(int i=0;i<count;++i){
   if(i%64==0)p=0;
   int t=i+i/64;
   p=(p<<8)|query[t]; u8 b=query[t+1];
   bucket[i]=bin(query[t]);
   double f=(uni[b]+.5)/(length+128.), w=f;
   for(int k=1;k<=4;++k){
     if(k<=i%64+1){
       u64 c=context(p,k);
       auto z=C.find(c);
       if(z!=C.end()){
         auto el=W.find((c<<8)|b);
         double cnt=el==W.end()?0.:el->second;
         double n=z->second.n,nchild=z->second.k;
         f=(cnt+8.*f)/(n+8.);
         w=(cnt+nchild*w)/(n+nchild);
       }
     }
     if(k>=2)scores[5*i+k-2]=f;
     if(k>=3)scores[5*i+k]=w;
   }
 }
 info[3]=std::chrono::duration<double>(Clock::now()-start).count()-info[2];
}
constexpr int N=5;
using vec=std::array<double,N>;
extern "C" void inference(int batches,int len,int wait,const double* E,const u8* B,const double* pi,const double* F,double* scores,double* stat) {
 std::fill(stat,stat+17,0.);
 for(int b=0;b<batches;++b){
   vec av[64],re[64];double norm[64];
   double ll=0.;
   for(int t=0;t<len;++t){
     int id=b*len+t;
     const double f=t==0?0.:F[B[id]];
     double switchmass=t==0?0.:f*std::accumulate(av[t-1].begin(),av[t-1].end(),0.);
     double z=0.;
     for(int i=0;i<N;++i){
       double move=switchmass*pi[i];
       double base=t==0?pi[i]:av[t-1][i]*(1.-f)+re[t-1][i];
       av[t][i]=E[N*id+i]*(base+(wait?0.:move));
       re[t][i]=wait?E[N*id+i]*move:0.;
       z+=av[t][i]+re[t][i];
     }
     norm[t]=z;
     ll-=std::log(z);
     for(int i=0;i<N;++i){av[t][i]/=z;re[t][i]/=z;}
   }
   scores[b]=ll;
   vec ba,br;ba.fill(1.);br.fill(1.);
   for(int t=len-1;t>=1;--t){
     int id=b*len+t;
     int g=B[id];double f=F[g], sum=0.,stay=0.;
     double eligible=std::accumulate(av[t-1].begin(),av[t-1].end(),0.);
     vec val;
     for(int i=0;i<N;++i){
       double e=E[N*id+i]/norm[t];
       double arrival=pi[i]*e*(wait?br[i]:ba[i]);
       stat[i]+=f*eligible*arrival;
       sum+=arrival;
       val[i]=e*ba[i];
       stay+=(1.-f)*av[t-1][i]*val[i];
     }
     stat[5+g]+=f*eligible*sum;
     stat[11+g]+=stay;
     for(int i=0;i<N;++i){
       br[i]=val[i];ba[i]=(1.-f)*val[i]+f*sum;
     }
   }
   for(int i=0;i<N;++i)stat[i]+=av[0][i]*ba[i];
 }
}
