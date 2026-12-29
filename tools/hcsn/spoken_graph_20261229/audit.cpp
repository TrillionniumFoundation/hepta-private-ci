// Independent distance paths and direct writes, using only the fixed signal arrays
// and externally assigned support and query indices. The input contains no query labels.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;

using Signal=array<array<float,32>,32>;
using Input=array<array<float,16>,32>;
using Fold=array<array<int,6>,40>;
using Query=array<int,360>;
using T=array<array<int16_t,32>,16>;
using U=int64_t;
using Lattice=array<array<U,17>,17>;
constexpr U top=U(1)<<55;
void require(bool ok){if(!ok)throw runtime_error("independent audit");}
template<typename X> void receive(X& v){
    require(fread(&v,sizeof v,1,stdin)==1);
}
template<typename X> void send(const X& v){
    require(fwrite(&v,sizeof v,1,stdout)==1);
}

void direct(const vector<Input>& x,const Fold& g,const Query& q){
    for(int i:q){
        double euclidean=1e200,warped=1e200;
        unsigned char a=255,b=255;
        for(int j=0;j<40;j++)for(int k:g[j]){
            double d[33][33]{};
            for(int t=1;t<=32;t++)d[0][t]=d[t][0]=1e200;
            double fixed=0;
            for(int t=1;t<=32;t++)for(int v=1;v<=32;v++){
                double e=0;
                for(int c=0;c<16;c++){
                    double h=double(x[i][t-1][c])-x[k][v-1][c];
                    e+=h*h;
                }
                fixed+=t==v?e:0;
                d[t][v]=e+min({d[t-1][v-1],d[t-1][v],d[t][v-1]});
            }
            if(fixed<euclidean){euclidean=fixed;a=j/4;}
            if(d[32][32]<warped){warped=d[32][32];b=j/4;}
        }
        send(a);send(b);
    }
}

T normalized(const Signal& signal,int variant,int source){
    T out{};
    double f=source?exp(-.75*.91):0,s=source?exp(-.75*.135):0;
    for(int side=0;side<2;side++){
        double total=0;
        double frame[16]{},y[16][16]{};
        for(int i=0;i<16;i++)for(int c=0;c<16;c++){
            for(int t=2*i;t<2*i+2;t++){
                const auto& v=signal[t];
                double a=v[c],b=v[16+c];
                double prest=t?signal[t-1][c]:0,past=t?signal[t-1][16+c]:0;
                double u=(a-f*prest)/(1-f),w=(b-s*past)/(1-s);
                double x=side?b:a;
                if(variant==1&&!side)x=float(a+2*(u-w));
                if(variant==2&&!side)x=float(u);
                if(variant==3)x=a;
                if(variant==4)x=b;
                y[i][c]+=x*.5;
            }
            double square=y[i][c]*y[i][c];
            total+=square;
            frame[i]+=square;
        }
        require(total>0&&isfinite(total));
        for(int i=0;i<16;i++)for(int c=0;c<16;c++){
            auto v=round(y[i][c]*4096/sqrt(total/8+14*frame[i]));
            require(abs(v)<=1095);
            out[i][16*side+c]=int16_t(v);
        }
    }
    return out;
}

// Score in full 64-bit signed integers. q is scaled only inside the local comparison.
template<int Scale> U distance(const T& q,const T& p,Lattice& d,int radius=3){
    for(auto& row:d)row.fill(top);
    d[0][0]=0;
    for(int t=1;t<=16;t++)for(int v=1;v<=16;v++)if(abs(t-v)<=radius){
        U h=0;
        for(int k=0;k<32;k++){
            const U gap=Scale*q[t-1][k]-p[v-1][k];
            h+=gap*gap;
        }
        d[t][v]=min({d[t-1][v-1],d[t-1][v],d[t][v-1]})+h;
    }
    return d[16][16];
}

T interpolate(const T& value,const T& center){
    Lattice d;
    distance<1>(value,center,d);
    double rows[16][32]{};
    double multiplicity[16]{};
    int i=16,j=16;
    while(i>0&&j>0){
        for(int c=0;c<32;c++)rows[j-1][c]+=value[i-1][c];
        ++multiplicity[j-1];
        const U m=min({d[i-1][j-1],d[i-1][j],d[i][j-1]});
        if(m==d[i-1][j-1]){--i;--j;}
        else if(m==d[i-1][j])--i;
        else --j;
    }
    require(i==0&&j==0);
    T aligned{};
    for(int t=0;t<16;t++)for(int c=0;c<32;c++)
        aligned[t][c]=int16_t(round(rows[t][c]/multiplicity[t]));
    return aligned;
}

// n=0 is the flat mean, n=1 a single aligned mean, n=2 the two-center graph.
vector<T> make_graph(const vector<T>& features,const Fold& sets,int n){
    vector<T> out;
    Lattice scratch;
    for(const auto& group:sets){
        U table[6][6];
        for(int i=0;i<6;i++)for(int j=0;j<6;j++)
            table[i][j]=distance<1>(features[group[i]],features[group[j]],scratch);
        int a=0,b=0;
        U opt=top;
        for(int i=0;i<6;i++)for(int j=(n==2?i+1:i);j<(n==2?6:i+1);j++){
            U objective=0;
            for(int k=0;k<6;k++)objective+=min(table[k][i],table[k][j]);
            if(objective<opt){opt=objective;a=i;b=j;}
        }
        for(int center:{a,b}){
            int count=0;
            int agg[16][32]{};
            for(int k=0;k<6;k++){
                int nearest=k==b||table[k][b]<table[k][a]?b:a;
                if(nearest!=center)continue;
                auto v=features[group[k]];
                if(n)v=interpolate(v,features[group[center]]);
                ++count;
                for(int t=0;t<16;t++)for(int c=0;c<32;c++)agg[t][c]+=v[t][c];
            }
            require(count);
            T sum{};
            for(int t=0;t<16;t++)for(int c=0;c<32;c++)
                sum[t][c]=int16_t(round(6.0*agg[t][c]/count));
            out.push_back(sum);
            if(n!=2)break;
        }
    }
    return out;
}

void evaluate(const vector<T>& encoded,const vector<T>& bank,const Query& queries,int radius){
    Lattice d;
    for(int i:queries){
        array<U,10> by_digit{};
        by_digit.fill(top);
        for(unsigned row=0;row<bank.size();row++){
            int digit=10*row/bank.size();
            by_digit[digit]=min(by_digit[digit],distance<6>(encoded[i],bank[row],d,radius));
        }
        auto best=static_cast<unsigned char>(min_element(by_digit.begin(),by_digit.end())-by_digit.begin());
        send(best);
    }
}

int main(){
    array<Fold,3> folds{};
    array<Query,3> queries{};
    for(int i=0;i<3;i++){receive(folds[i]);receive(queries[i]);}
    vector<Input> raw(720);
    for(auto& v:raw)receive(v);
    for(int i=0;i<3;i++)direct(raw,folds[i],queries[i]);
    for(int source=0;source<6;source++){
        vector<Signal> x(720);
        if(source<2){
            for(int i=0;i<720;i++)for(int c=0;c<32;c++){
                const double r=exp(-.75*(c>=16?.135:.91));
                double h=0;
                for(int t=0;t<32;t++){
                    double current=raw[i][t][c%16];
                    h=r*h+(1-r)*current;
                    x[i][t][c]=float(source?h:current);
                }
            }
        }else for(auto& row:x)receive(row);
        for(int variant=0;variant<(source?5:2);variant++){
            vector<T> z;
            for(const auto& row:x)z.push_back(normalized(row,variant,source));
            for(int i=0;i<3;i++){
                for(int n=variant?2:0;n<=2;n++){
                    auto graph=make_graph(z,folds[i],n);
                    if(!n)evaluate(z,graph,queries[i],0);
                    evaluate(z,graph,queries[i],3);
                    if(variant==1)for(const auto& field:graph)send(field);
                }
            }
        }
    }
    require(fgetc(stdin)==EOF);
}
