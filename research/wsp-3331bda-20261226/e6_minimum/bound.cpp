// Per-neuron, per-support interval verifier. See THEORY.zh.md.
// Build without fast-math. The caller checks task order, counts and successful exits.
#include <limits>
static_assert(std::numeric_limits<double>::is_iec559);
#include <cstring>
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <vector>
#include <array>
#include <cstdlib>
using namespace std;

constexpr int S=10,N=5,F=91,Q=4;
constexpr double R=.625;
double X[S][F],W[Q][48],Z[S][48],M[S][Q];
long long calls=0,lim=30000000;
int n,i,J[N],maxdepth;
double threshold,seed;
double base[Q],coef[Q][N][S];
inline double sq(double v){return v*v;}
struct Box {double mid[N],rad[N];};
const double lip=.77;
double sumsq(const double *v){
    double q=0;
    for(int a=0;a<Q;a++)q+=v[a]*v[a];
    return q;
}
double slope[S],dev[S],center[S],r[S],dif[S];
double upper(const double c[S]){
    // Bound absolute error of sum_s c_s (eta_s - eta0_s)
    double w=0;
    for(int t:{2,4,6,8,9}) w+=abs(c[t])*dev[t];
    w+=min({abs(c[1])*dev[1]+abs(c[5])*dev[5],
            abs(c[1]+c[5])*dev[1]+abs(c[5])*dif[5],
            abs(c[1]+c[5])*dev[5]+abs(c[1])*dif[5]});
    double m=abs(c[0])*dev[0]+abs(c[3])*dev[3]+abs(c[7])*dev[7];
    for(int mask=1;mask<4;mask++){
        double a=c[0]+((mask&1)?c[3]:0)+((mask&2)?c[7]:0);
        m=min(m,abs(a)*dev[0]+abs(c[3])*((mask&1)?dif[3]:dev[3])+abs(c[7])*((mask&2)?dif[7]:dev[7]));
    }
    return w+m;
}

bool branch(Box b,int level=0){
    if(++calls>lim)return false;
    // The split and the norm clip are widened to retain shared endpoints.
    maxdepth=max(maxdepth,level);
    double budget=0;
    for(int j=0;j<n;j++)budget+=sq(max(0.,abs(b.mid[j])-b.rad[j]));
    if(budget>R*R+1.e-9)return true;
    for(int j=0;j<n;j++){
        double possible=sqrt(max(1.e-8,R*R+1.e-8-budget+sq(max(0.,abs(b.mid[j])-b.rad[j]))));
        double lo=max(b.mid[j]-b.rad[j],-possible),hi=min(b.mid[j]+b.rad[j],possible);
        if(lo>hi)return true;
        b.mid[j]=(lo+hi)/2;b.rad[j]=(hi-lo)/2+1.e-12;
    }
    double h[Q];
    for(int a=0;a<Q;a++)h[a]=W[a][i];
    for(int t=0;t<S;t++){
        double z=Z[t][i],radius=0;
        for(int j=0;j<n;j++){
            double e=X[t][J[j]];
            z+=b.mid[j]*e;radius+=b.rad[j]*abs(e);
        }
        r[t]=radius;center[t]=z;
        double v=tanh(z);
        for(int a=0;a<Q;a++)h[a]+=M[t][a]*v;
        slope[t]=1-v*v;
        dev[t]=min(lip/2*radius,max(slope[t],1-slope[t]));
    }
    // Integrated tanh slopes differ less between paired, nearby inputs.
    for(int t:{3,5,7}){
        int s=(t==5)?1:0;
        double gap=abs(center[s]-center[t]);
        double dx=0;
        for(int j=0;j<n;j++)dx+=b.rad[j]*abs(X[t][J[j]]-X[s][J[j]]);
        dif[t]=min(lip*(gap+dx*.5)+abs(slope[t]-slope[s]),
                   lip*dx*.5+min(r[t],r[s])*(gap+2*dx/3));
    }
    double v=sumsq(h)-seed;
    for(int j=0;j<n;j++)v-=sq(b.mid[j]);
    if(v>threshold+1.e-8&&level>0){
        double norm=0;
        for(int j=0;j<n;j++)norm+=sq(b.mid[j]);
        if(norm<=R*R){
            printf("violation %.9f %.9f depth %d\n",v,threshold,level);
            return false;
        }
    }
    double grad[N],err[N],a2[N],ssq=0;
    for(int j=0;j<n;j++){
        double g[S]={};
        a2[j]=0;
        for(int a=0;a<Q;a++){
            double term=0;
            const double *c=coef[a][j];
            for(int t=0;t<S;t++){
                term+=slope[t]*c[t];
                g[t]+=h[a]*c[t];
            }
            a2[j]+=sq(abs(term)+upper(c));
        }
        grad[j]=-b.mid[j];
        for(int t=0;t<S;t++)grad[j]+=slope[t]*g[t];
        err[j]=upper(g);
        ssq+=a2[j];
    }
    // Cauchy on the sum of squared column norms leaves separable quadratics.
    double ub=v,worst=-1;
    int split=-1;
    for(int j=0;j<n;j++){
        double q=1-ssq;
        double absg=abs(grad[j])+err[j];
        double d=(q>0)?min(b.rad[j],absg/q):b.rad[j];
        ub+=2*absg*d-q*d*d;
        double score=b.rad[j]*(err[j]+absg*.05+sqrt(a2[j])*b.rad[j]);
        if(score>worst){split=j;worst=score;}
    }
    if(ub<threshold-1.e-5)return true;
    if(level>60||split<0)return false;
    b.rad[split]=b.rad[split]*.5+1.e-12;
    b.mid[split]-=b.rad[split]-1.e-12;
    if(!branch(b,level+1))return false;
    b.mid[split]+=2*(b.rad[split]-1.e-12);
    return branch(b,level+1);
}

bool check(int count){
    n=count;
    for(int a=0;a<Q;a++){
        base[a]=W[a][i];
        for(int t=0;t<S;t++){
            base[a]+=M[t][a]*tanh(Z[t][i]);
            for(int j=0;j<n;j++)coef[a][j][t]=M[t][a]*X[t][J[j]];
        }
    }
    seed=sumsq(base);
    Box b{};
    for(int j=0;j<n;j++)b.rad[j]=R;
    return branch(b);
}

int cols[86],cnt,n_total;
long long total,tries,peak;
int depth;
bool enumerate(int pos,int l){
    if(pos==n_total||l==cnt){
        int m=pos;
        if(m<n_total)J[m++]=85+(n_total-pos);
        calls=0;maxdepth=0;
        if(!check(m)){
            printf("failed %d %d %.10f ",i,n_total,threshold);
            for(int z=0;z<m;z++)printf("%d ",J[z]);
            printf("\n");
            return false;
        }
        total+=calls;tries++;peak=max(peak,calls);depth=max(depth,maxdepth);
        return true;
    }
    J[pos]=cols[l];
    return enumerate(pos+1,l+1)&&enumerate(pos,l+1);
}
int main(){
    for(int s=0;s<S;s++){
        for(int j=0;j<86;j++)if(scanf("%lf",X[s]+j)!=1)abort();
        for(int j=1;j<=N;j++)X[s][85+j]=sqrt(double(j));
    }
    auto read=[](auto &A){ for(auto &r:A)for(double &v:r)if(scanf("%lf",&v)!=1)abort(); };
    read(Z);read(W);read(M);
    while(scanf("%d%d%lf%d",&i,&n_total,&threshold,&cnt)==4){
        if(i<0||i>=48||n_total<1||n_total>N||cnt<0||cnt>85)abort();
        for(int j=0;j<cnt;j++)if(scanf("%d",cols+j)!=1||cols[j]<0||cols[j]>=85)abort();
        total=tries=peak=depth=0;
        bool result=enumerate(0,0);
        printf("%d %d %d %lld %lld %lld %d\n",i,n_total,result,tries,total,peak,depth);
        fflush(stdout);
    }
}
