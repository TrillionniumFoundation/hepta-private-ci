// Refit each selected model for each independent within-block circular shift.
#include <algorithm>
#include <cstdint>
#include <vector>
using std::vector;
constexpr int L=2000,N=5;
using I=std::int32_t;
extern "C" void refit(const std::uint8_t* events, int rows,const I* y,int n,
                      const I* offsets,int runs,I* out){
    vector<int> hats[N];
    vector<vector<int>> obs(N*runs);
    for(int j=0;j<runs;++j){
        for(int k=0;k<n;++k){
            int i=y[k]/L;
            obs[N*j+i].push_back((y[k]%L+offsets[N*j+i])%L);
        }
        for(int i=0;i<N;++i)
            std::sort(obs[N*j+i].begin(),obs[N*j+i].end());
    }
    // Per fold: train hits, train denominator, held hits, held denominator, row.
    for(int k=0;k<runs*N;++k) {
        out[k*5]=-1;
        out[k*5+1]=1;
    }
    for(int c=0;c<rows;++c){
        int totals[N],den=n;
        for(int i=0;i<N;++i){
            hats[i].clear();
            for(int j=0;j<L;++j)
                if(events[(c*N+i)*L+j])hats[i].push_back(j);
            totals[i]=hats[i].size()+obs[i].size();
            den+=hats[i].size();
        }
        for(int j=0;j<runs;++j){
            int count=0,hits[N]={};
            for(int i=0;i<N;++i){
                auto &t=obs[N*j+i];
                auto &p=hats[i];
                size_t a=0,b=0;
                while(a<t.size()&&b<p.size()){
                    if(t[a]+40<p[b])++a;
                    else if(p[b]+40<t[a])++b;
                    else {++a;++b;++hits[i];}
                }
                count+=hits[i];
            }
            for(int i=0;i<N;++i){
                I* ptr=out+(N*j+i)*5;
                int tp=count-hits[i],sum=den-totals[i];
                if(tp*ptr[1]>ptr[0]*sum){
                    ptr[0]=tp;ptr[1]=sum;
                    ptr[2]=hits[i];ptr[3]=totals[i];ptr[4]=c;
                }
            }
        }
    }
}
