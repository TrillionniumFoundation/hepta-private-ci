// Sealed old features only. All clock arms have the same table extent and search budget.
#include <algorithm>
#include <array>
#include <dlfcn.h>
#include <fstream>
#include <memory>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
using U=uint64_t;
using S=array<array<float,32>,32>;
using X=array<array<float,16>,32>;
using Frame=array<int16_t,32>;
using Track=array<Frame,32>;
using Points=array<Track,360>;
constexpr U INF=U(1)<<60;
constexpr int N=360;
static_assert(sizeof(Track)==2048);
void need(bool v){if(!v)throw runtime_error("field validation");}
template<class V> vector<V> read_input(){
    vector<V> z(720);
    need(fread(z.data(),sizeof(V),720,stdin)==720);
    return z;
}
S smooth(const X& x){
    S z{};
    for(int c=0;c<32;c++){
        double a=exp(-.75*(c<16?.91:.135)),v=0;
        for(int i=0;i<32;i++){
            v=a*v+(1-a)*x[i][c%16];
            z[i][c]=float(v);
        }
    }
    return z;
}

Track convert(const X& x,const S& h,int mode,double loc,int shift=0){
    double a=exp(-.75*.91),b=exp(-.75*.135);
    double y[32][32]{},tot[2]{},row[2][32]{};
    auto ema=smooth(x);
    for(int t=0;t<32;t++)for(int c=0;c<16;c++){
        double p=x[t][c],f=h[t][c],s=h[t][16+c];
        double u=(f-a*(t?h[t-1][c]:0))/(1-a);
        double v=(s-b*(t?h[t-1][c+16]:0))/(1-b);
        double delta=x[min(31,t+2)][c]-x[max(0,t-2)][c];
        double rate=(f-s);
        double r=f-ema[t][c];
        double w=s-ema[t][16+c];
        double q=p;
        double z=0;
        switch(mode){
            case 0:z=p;break;
            case 1:z=delta;break;
            case 2:z=rate;break;
            case 3:z=s;break;
            case 4:q=f;z=s;break;
            case 5:q=f;z=rate;break;
            case 6:z=u-v;break;
            case 7:z=r;break;
            case 8:z=w;break;
            case 9:z=r-w;break;
            case 10:z=f;break;
            case 11:z=p-f;break;
            case 12:z=u-v+.018*p;break;
            case 13:z=f-s-.75*(ema[t][c]-ema[t][16+c]);break;
            case 14:z=p*p*p;break;
            case 15:z=ema[t][c]*ema[t][c]*ema[t][c];break;
            case 16:z=f*f*f;break;
            case 17:z=s*s*s;break;
            case 18:z=rate*rate*rate;break;
            case 19:z=r*r*r;break;
            case 20:z=w*w*w;break;
            case 21:z=r-w*.5;z=z*z*z;break;
            case 22:z=r+f*.04;break;
            case 23:z=w+s*.04;break;
            case 24:z=(u-v)+.016*f;break;
            case 25:z=(u-v)-.015*rate;break;
            case 26:z=p*f*f;break;
            case 27:z=p*rate*rate;break;
            case 28:z=p*s*s;break;
            case 29:z=p*r*r;break;
            case 30:z=p*w*w;break;
            case 31:z=p-2*f+s;break;
            case 32:z=r+.025*ema[t][c];z=z*z*z;break;
            case 33:z=r+.025*ema[t][c];break;
            case 34:z=p+r*4;break;
            case 35:z=delta*rate;break;
            case 36:z=f-s+4*(r-w);break;
            case 37:q=f;z=p*s*s;break;
            case 38:q=u;z=p*s*s;break;
            case 39:q=f;z=f*s*s;break;
            case 40:q=p;z=(u-v)*s*s;break;
            case 41:q=p;z=f*s*s;break;
            case 42:q=p;z=(f-s)*s*s;break;
            case 43:q=p;z=(p-f)*s*s;break;
            case 44:q=p;z=(p+.25*(f-s))*s*s;break;
            default:throw runtime_error("arm");
        }
        y[t][c]=q;y[t][16+c]=z;
        tot[0]+=q*q;tot[1]+=z*z;
        row[0][t]+=q*q;row[1][t]+=z*z;
    }
    Track track{};
    for(int i=0;i<32;i++)for(int j=0;j<32;j++){
        int side=j/16;
        int t=side?(i+shift)%32:i;
        double den=(1-loc)*tot[side]+loc*32*row[side][t];
        need(den>0&&isfinite(den));
        int norm=int(round(4096*y[t][j]/sqrt(den)));
        need(abs(norm)<=832);
        track[i][j]=int16_t(norm);
    }
    return track;
}

struct Dist{
    U d;
    int id;
    bool operator<(const Dist& other)const{return d==other.d?id<other.id:d<other.d;}
};
using Scores=array<Dist,N>;
using Pool=array<array<Dist,24>,10>;

template<int Width>
inline int local(const int16_t* x,const int16_t* y){
    int sum=0;
    for(int i=0;i<Width;i++){const int d=x[i]-y[i];sum+=d*d;}
    return sum;
}

template<int Type=0>
U align_cost(const Track& x,const Track& y,int band,int num,int den){
    U v[33];
    fill(v,v+33,INF);v[0]=0;
    for(int i=0;i<32;i++){
        int l=max(0,i-band),r=min(i+band,31);
        U diag=v[l];v[l]=INF;
        for(int j=l;j<=r;j++){
            const auto a=x[i].data(),b=y[j].data();
            U d=U(local<16>(a,b))*den+U(local<16>(a+16,b+16))*num;
            if constexpr(Type==1)d*=min(i+j,62-i-j)<12?2:1;
            if constexpr(Type==2)d*=max(i,j)>22?2:1;
            U up=v[j+1];
            v[j+1]=d+min({diag,up,v[j]});
            diag=up;
        }
    }
    return v[32];
}


using D40=array<U,40>;
using Support=array<int,240>;
using Radius=array<U,240>;
using HIA=uint32_t(*)(const void*,uint64_t,void*,uint64_t);
constexpr U PAIR_LIMIT=63ULL*16*1664*1664*3;

struct Fold{
    array<Track,240> table{};
    Radius radius{};
    Support id{};
};
using Matrix=array<array<U,N>,N>;
using FoldArray=array<Fold,3>;

Track timing(const Track& y,int policy){
    Track out{};
    for(int i=0;i<32;i++){
        // +/- half-speed perturbation on the projected axis only.
        int m=62*i+policy*i*(31-i);
        int u=m/62,v=min(u+1,31),r=m%62;
        need(u>=0&&v<32);
        for(int c=0;c<32;c++){
            int z=y[u][c]*(62-r)+y[v][c]*r;
            out[i][c]=int16_t((z<0?-1:1)*((abs(z)+31)/62));
        }
    }
    return out;
}

void write_read(const string& key,Fold& bank){
    const string filename=key+".weights";
    {
        ofstream f(filename,ios::binary);
        f.write(reinterpret_cast<const char*>(bank.table.data()),sizeof bank.table);
        f.write(reinterpret_cast<const char*>(bank.radius.data()),sizeof bank.radius);
        f.close();
        need(bool(f));
    }
    Fold copy{};
    ifstream f(filename,ios::binary);
    f.read(reinterpret_cast<char*>(copy.table.data()),sizeof copy.table);
    f.read(reinterpret_cast<char*>(copy.radius.data()),sizeof copy.radius);
    need(f&&f.peek()==EOF&&copy.table==bank.table&&copy.radius==bank.radius);
    bank.table=copy.table;
    bank.radius=copy.radius;
}

void build(Fold& bank,int k,const Points& support,const Matrix& geometry,int calibration){
    int m=0;
    for(int i=0;i<N;i++)if(i/120!=k){
        bank.id[m]=i;
        bank.table[m++]=support[i];
    }
    need(m==240);
    for(int i=0;i<240;i++){
        int a=bank.id[i];
        vector<U> near;
        for(int b:bank.id){
            if(a/60==b/60)continue;
            if(calibration==1&&a/6%10!=b/6%10)continue;
            near.push_back(geometry[a][b]);
        }
        need(near.size()==(calibration==1?18:180));
        nth_element(near.begin(),near.begin()+2,near.end());
        bank.radius[i]=calibration==0?0:near[2];
        need(bank.radius[i]<=PAIR_LIMIT);
    }
}

struct Decision{
    int digit,site_a,site_b;
    U margin;
    bool different;
};

Decision decide(const Radius& cost,int vote,HIA fn,int remove=-1){
    array<Dist,40> first;
    array<Dist,10> low,next;
    first.fill(Dist{INF,999});low.fill(Dist{INF,999});next.fill(Dist{INF,999});
    for(int j=0;j<240;j++)if(j!=remove){
        const int digit=j/6%10;
        auto& local=first[4*digit+j/60];
        Dist item{cost[j],j};
        local=min(local,item);
        if(item<low[digit])swap(item,low[digit]);
        next[digit]=min(next[digit],item);
    }
    D40 energy{};
    array<int,40> partner{};
    for(int j=0;j<40;j++){
        int digit=j/4;
        Dist other{INF,999};
        for(int i=4*digit;i<4*digit+4;i++)if(i!=j)other=min(other,first[i]);
        partner[j]=other.id;
        U a=first[j].d,b=other.d;
        U e=vote==0?4*a:vote==4?2*(a+b):2*a+b+next[digit].d;
        need(e<=20*PAIR_LIMIT);
        // 6^2 converts the stored single-shot path to the old six-shot convention.
        // 2^16 corrects Q12 squared to Q20 squared. Divide by 3*4*4.
        energy[j]=e*49152;
    }
    const int slot=int(min_element(energy.begin(),energy.end())-energy.begin());
    const int win=slot/4;
    U second=INF;
    for(int j=0;j<40;j++)if(j/4!=win)second=min(second,energy[j]);
    bool different=false;
    if(fn){
        array<U,10> words{};
        need(fn(energy.data(),320,words.data(),80)==0);
        for(int d=0;d<10;d++){
            U own=INF,other=INF;
            for(int j=0;j<40;j++){
                U& v=(j/4==d?own:other);
                v=min(v,energy[j]);
            }
            U bias=U(1)<<27,D=36ULL<<40,dist=max(own,other)-min(own,other);
            U count=U((__uint128_t(dist)*bias+D/2)/D);
            need(words[d]==(own<=other?bias+min(count,bias):bias-min(count,bias)));
        }
        different=int(max_element(words.begin(),words.end())-words.begin())!=win;
    }
    return {win,first[slot].id,partner[slot],second-energy[slot],different};
}

void one(const string& key,int k,const Fold& bank,const Matrix& q,int vote,HIA fn,bool influence){
    string pred;
    int differences=0;
    const U max_radius=*max_element(bank.radius.begin(),bank.radius.end());
    string first,second;
    vector<int> sites;
    for(int i=0;i<N;i++){
        Radius costs{};
        for(int j=0;j<240;j++){
            U d=q[i][bank.id[j]];
            need(d<=PAIR_LIMIT);
            costs[j]=4*d+max_radius-bank.radius[j];
        }
        Decision d=decide(costs,vote,fn);
        pred+=char('0'+d.digit);
        differences+=d.different;
        if(influence){
            need(vote==4&&d.site_a/60!=d.site_b/60);
            first+=char('0'+decide(costs,vote,nullptr,d.site_a).digit);
            second+=char('0'+decide(costs,vote,nullptr,d.site_b).digit);
            sites.push_back(bank.id[d.site_a]);sites.push_back(bank.id[d.site_b]);
        }
    }
    printf("A %d %s %s %d\n",k,key.c_str(),pred.c_str(),differences);
    if(influence){
        printf("I %d %s %s %s",k,key.c_str(),first.c_str(),second.c_str());
        for(int j:sites)printf(" %d",j);
        putchar('\n');
    }
}

void execute(const string& key,const vector<X>& raw,const vector<S>& features,int mode,
             bool full,HIA fn){
    Points train{},queries{};
    for(int j=0;j<N;j++){
        int i=(j/6)*12+j%6;
        train[j]=convert(raw[i],features[i],mode,.75);
        queries[j]=convert(raw[i+6],features[i+6],mode,.75);
    }
    Matrix geometry{};
    for(int i=0;i<N;i++)for(int j=0;j<i;j++)
        geometry[i][j]=geometry[j][i]=align_cost(train[i],train[j],9,1,2);
    FoldArray bank{};
    for(int k=0;k<3;k++){
        build(bank[k],k,train,geometry,1);
        write_read(key+"."+to_string(k),bank[k]);
    }
    // Each support has two identical stored replicas. The query distance cache
    // reads the first stored copy. Each fold reads only its own allowed columns.
    array<const Track*,N> stored{};
    for(auto& b:bank)for(int j=0;j<240;j++){
        int i=b.id[j];
        if(stored[i])need(*stored[i]==b.table[j]);
        else stored[i]=&b.table[j];
    }
    for(auto p:stored)need(p!=nullptr);
    auto q=make_unique<Matrix>();
    for(int condition=0;condition<(full?5:1);condition++){
        static const string suffix[]={".main",".early",".late",".shift",".diagonal"};
        int width=condition==4?0:9;
        for(int i=0;i<N;i++){
            Track x=queries[i];
            if(condition==1||condition==2)x=timing(x,condition==1?1:-1);
            if(condition==3)for(int t=0;t<32;t++)for(int c=16;c<32;c++)
                x[t][c]=queries[i][(t+8)%32][c];
            for(int j=0;j<N;j++)(*q)[i][j]=align_cost(x,*stored[j],width,1,2);
        }
        for(int k=0;k<3;k++){
            one(key+suffix[condition],k,bank[k],*q,4,fn,condition==0&&full);
            if(!condition){
                auto other=make_unique<Fold>();
                build(*other,k,train,geometry,0);
                one(key+".plain",k,*other,*q,4,fn,false);
                one(key+".nearest",k,*other,*q,0,fn,false);
                build(*other,k,train,geometry,2);
                one(key+".broad",k,*other,*q,4,fn,false);
                one(key+".pooled",k,*other,*q,5,fn,false);
            }
        }
    }
}

int main(int argc,char** argv){
    need(argc==2);
    void* module=dlopen(argv[1],RTLD_LOCAL|RTLD_NOW);
    need(module!=nullptr);
    auto fn=reinterpret_cast<HIA>(dlsym(module,"distance_drives"));
    need(fn!=nullptr);
    auto raw=read_input<X>();
    vector<S> ema;
    for(const auto& v:raw)ema.push_back(smooth(v));
    execute("raw",raw,ema,0,true,fn);
    execute("delta",raw,ema,1,false,fn);
    execute("ema",raw,ema,28,true,fn);
    execute("ema_pair",raw,ema,44,true,fn);
    execute("ema_edge",raw,ema,43,false,fn);
    execute("ema_cube",raw,ema,15,false,fn);
    execute("ema_rate",raw,ema,42,false,fn);
    for(string name:{"original","0.1B","0.5B","1B"}){
        auto x=read_input<S>();
        execute(name,raw,x,28,name!="original",fn);
        execute(name+"_pair",raw,x,44,false,fn);
        if(name=="0.1B"){
            execute("carrier",raw,x,22,false,fn);
            execute("slow_residual",raw,x,8,false,fn);
        }
    }
    need(fgetc(stdin)==EOF);
}
