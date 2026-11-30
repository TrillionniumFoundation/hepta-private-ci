#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

using S=std::array<double,6>;
using F=std::array<double,3>;
using M=std::array<S,6>;
using Q=std::array<F,6>;
constexpr int C=20;
struct Power{M matrix{};Q output{};};
struct Branch{std::uint32_t mask=0;std::vector<int> ids;std::array<double,C> weight{};double zero=0;M base{};std::vector<Power> powers;};
struct Model{std::array<Branch,C> rows;std::array<M,65> bank{};Q quotes{};bool is_lif=false;bool skip=false;};
S move_state(const S& s,const M& k){S r{};for(int i=0;i<6;++i)for(int j=0;j<6;++j)r[j]+=s[i]*k[i][j];return r;}
F observe(const S& s,const Q& out){F r{};for(int i=0;i<6;++i)for(int j=0;j<3;++j)r[j]+=s[i]*out[i][j];return r;}
M at(const Model& m,double drive){
    const double v=32.*(1.+std::tanh(drive));const int ix=std::min(63,static_cast<int>(v));
    const double f=v-ix;M out{};
    for(int i=0;i<6;++i)for(int j=0;j<6;++j)out[i][j]=m.bank[ix][i][j]+f*(m.bank[ix+1][i][j]-m.bank[ix][i][j]);
    return out;
}
extern "C" Model* build(const double* table,const double* feat,const double* mixer,const double* mu,const double* sd,int ticks,int lif,int jump){
    auto* m=new Model;m->is_lif=lif;m->skip=jump;
    for(int a=0;a<65;++a)for(int i=0;i<6;++i)for(int j=0;j<6;++j)m->bank[a][i][j]=table[(a*6+i)*6+j];
    for(int i=0;i<6;++i)for(int j=0;j<3;++j)m->quotes[i][j]=feat[i*3+j];
    for(int c=0;c<C;++c){
        auto& row=m->rows[c];row.zero=mixer[c*21+20];
        for(int i=0;i<C;++i){row.weight[i]=mixer[c*21+i]/sd[i];row.zero-=row.weight[i]*mu[i];
            if(row.weight[i]!=0){row.mask|=std::uint32_t(1)<<i;row.ids.push_back(i);}}
        if(lif)continue;
        row.base=at(*m,row.zero);
        if(!jump)continue;
        Power p{};p.matrix=row.base;for(int i=0;i<6;++i)p.output[i]=observe(row.base[i],m->quotes);
        for(int width=1;width<=ticks/6;width*=2){
            row.powers.push_back(p);Power doubled{};
            for(int i=0;i<6;++i){
                doubled.matrix[i]=move_state(p.matrix[i],p.matrix);
                doubled.output[i]=observe(p.matrix[i],p.output);
                for(int j=0;j<3;++j)doubled.output[i][j]+=p.output[i][j];
            }
            p=doubled;
        }
    }
    return m;
}
extern "C" void destroy(Model* model){delete model;}
extern "C" void evaluate(const Model* model,const std::uint16_t* counts,int batch,int ticks,double* features,double* last,std::int64_t* metrics){
    std::fill(metrics,metrics+5,0);std::vector<std::uint32_t> flag(ticks);
    std::vector<std::array<double,C>> input(ticks);const int W=ticks/6;
    for(int n=0;n<batch;++n){
        for(int t=0;t<ticks;++t){std::uint32_t bits=0;for(int i=0;i<C;++i){
            int k=counts[(n*ticks+t)*C+i];if(k){bits|=std::uint32_t(1)<<i;input[t][i]=std::log1p(static_cast<double>(k));}
            else input[t][i]=0;
        }flag[t]=bits;}
        for(int c=0;c<C;++c){
            const auto& row=model->rows[c];S s{};if(!model->is_lif)s[2]=1.;
            for(int window=0;window<6;++window){F sum{};const int end=(window+1)*W;
                for(int t=window*W;t<end;){
                    const bool silent=(flag[t]&row.mask)==0;
                    int k=1;if(model->skip&&silent){while(t+k<end&&(flag[t+k]&row.mask)==0)++k;}
                    metrics[0]+=k;if(silent)metrics[1]+=k;
                    if(model->skip&&silent&&k>1){
                        ++metrics[2];
                        if(model->is_lif){double scale=std::pow(.8,k);for(int j=0;j<3;++j)s[j]*=scale;++metrics[3];}
                        else{int remaining=k,j=0;while(remaining){
                            if(remaining&1){const auto& p=row.powers[j];F v=observe(s,p.output);for(int u=0;u<3;++u)sum[u]+=v[u];s=move_state(s,p.matrix);++metrics[3];}
                            ++j;remaining>>=1;
                        }}
                    }
                    else{
                        double excess=0.;if(!silent){for(int i:row.ids)excess+=row.weight[i]*input[t][i];}
                        if(model->is_lif){
                            double drive=std::max(0.,excess);for(int j=0;j<3;++j){s[j]=.8*s[j]+drive;
                                if(s[j]>=.75+.25*j){sum[j]+=1.;s[j]=0.;}}
                        }else{
                            M active{};const M* ker=&row.base;
                            if(!silent){active=at(*model,row.zero+excess);ker=&active;}
                            s=move_state(s,*ker);F v=observe(s,model->quotes);
                            for(int j=0;j<3;++j)sum[j]+=v[j];
                        }
                        ++metrics[4];
                    }
                    t+=k;
                }
                for(int j=0;j<3;++j)features[((n*6+window)*20+c)*3+j]=sum[j]/W;
            }
            for(int j=0;j<6;++j)last[(n*20+c)*6+j]=s[j];
        }
    }
}
