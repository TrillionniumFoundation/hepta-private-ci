"""Reproduce the development-only grids. Never evaluates the fresh split."""
from pathlib import Path
import json
import tempfile
import subprocess
from run import RESEARCH, load, need

BASE = r'''// Direct writes to a local time axis. All reductions are single-threaded.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
using Cost = uint64_t;
constexpr int LEN=16, DIM=32, B=3, SCALE=4096;
using V=array<int32_t,DIM>;
using Field=array<V,LEN>;
using Bank=array<Field,40>;
using Raw=array<array<float,16>,32>;
using Pair=array<array<float,32>,32>;
using Group=array<int,6>;
using Support=array<Group,40>;
using Path=array<array<uint8_t,LEN>,LEN>;
using Ids=vector<int>;
const Cost INF=Cost{1}<<60;

void check(bool ok,const char* why){if(!ok)throw runtime_error(why);}
template<class T> vector<T> read_rows(int count){
    vector<T> table(count);
    check(fread(table.data(),sizeof(T),count,stdin)==size_t(count),"missing input");
    return table;
}
void emit(const string& tag,const vector<int>& pred){
    printf("%s ",tag.c_str());
    for(int p:pred){check(0<=p&&p<10,"digit");putchar('0'+p);}
    putchar('\n');
}

struct Layout{
    Support ref{};
    Ids test;
    Layout(int n,int fold) {
        int offset=0,slot=0;
        for(int s=0;s<6;s++){
            bool used=n==600?s<4:s/2!=fold;
            int count=(n==600&&!used)?6:12;
            for(int digit=0;digit<10;digit++){
                if(used)for(int k=0;k<6;k++)ref[4*digit+slot][k]=offset+k;
                for(int k=count-6;k<count;k++)test.push_back(offset+k);
                offset+=count;
            }
            slot+=used;
        }
        check(offset==n&&slot==4&&test.size()==360,"layout");
    }
};

Pair convert(const Raw& x,bool smooth){
    Pair z{};
    for(int arm=0;arm<2;arm++){
        const double r=exp(-.75*(arm?.135:.91));
        array<double,16> h{};
        for(int t=0;t<32;t++)for(int c=0;c<16;c++){
            double v=x[t][c];
            h[c]=r*h[c]+(1-r)*v;
            z[t][16*arm+c]=float(smooth?h[c]:v);
        }
    }
    return z;
}

void reference(const vector<Raw>& in,const Layout& layout){
    vector<int> nn,dtw;
    for(int t:layout.test){
        double flat=1e300,best=1e300;
        int a=-1,b=-1;
        for(int j=0;j<40;j++)for(int s:layout.ref[j]){
            double row[33]{},align=0;
            fill(row+1,row+33,1e300);
            for(int k=0;k<32;k++){
                double diag=row[0];row[0]=1e300;
                for(int m=0;m<32;m++){
                    double e=0;
                    for(int c=0;c<16;c++){
                        double v=double(in[t][k][c])-double(in[s][m][c]);e+=v*v;
                    }
                    if(k==m)align+=e;
                    double last=row[m+1];
                    row[m+1]=e+min(diag,min(last,row[m]));
                    diag=last;
                }
            }
            if(align<flat){flat=align;a=j/4;}
            if(row[32]<best){best=row[32];b=j/4;}
        }
        nn.push_back(a);dtw.push_back(b);
    }
    emit("nearest",nn);
    emit("dtw",dtw);
}

Field encode(const Pair& x,int mode){
    double y[LEN][DIM]{},avg[DIM]{};
    for(int t=0;t<LEN;t++)for(int c=0;c<DIM;c++){
        y[t][c]=.5*(double(x[2*t][c])+double(x[2*t+1][c]));
        avg[c]+=y[t][c]/LEN;
    }
    Field z{};
    double vec[LEN][DIM]{};
    for(int t=0;t<LEN;t++)for(int c=0;c<DIM;c++){
        int band=c%16;
        double w=y[t][c];
        const double slope=y[min(t+1,LEN-1)][band]-y[max(0,t-1)][band];
        if(mode==1)w-=avg[c];
        if(mode==4&&c>=16)w+=.5*slope-y[t][band];
        if(mode==5||mode==6)w-=.75*avg[c];
        if(mode==6&&c>=16)w+=.5*slope;
        if(mode==7&&band==0)w*=.25;
        if(mode==8)w=y[t][band];
        if(mode==9)w=y[t][16+band];
        if(mode==10&&c>=16)w=y[t][c]-y[max(t-1,0)][c];
        if(mode==11&&c>=16)w=slope;
        vec[t][c]=w;
    }
    for(int a=0;a<2;a++){
        double total=0;
        double frame[LEN]{};
        for(int t=0;t<LEN;t++)for(int c=16*a;c<16*a+16;c++){
            double v=vec[t][c];total+=v*v;frame[t]+=v*v;
        }
        check(total>0&&isfinite(total),"arm");
        for(int t=0;t<LEN;t++)for(int c=16*a;c<16*a+16;c++){
            double den=mode==3?(.125*total+.875*LEN*frame[t]):total;
            double scale=(a==1&&mode==2?.5:1.)*SCALE;
            double v=vec[t][c]*scale/sqrt(den);
            z[t][c]=int32_t(llround(v));
            check(abs(z[t][c])<=SCALE,"quantization");
        }
    }
    return z;
}

Cost local(const V& a,const V& b){
    Cost sum=0;
    for(int c=0;c<DIM;c++){
        const auto z=uint32_t(a[c]-b[c]);
        sum+=z*z; // |a-b|<=49152. The unsigned low 32 bits are the full square.
    }
    return sum;
}

// Fixed start and end. Break exact path ties by diagonal, then up, then left.
template<bool Back=false>
Cost match(const Field& q,const Field& p,int band,Path* path=nullptr){
    Cost cells[LEN+1][LEN+1];
    for(auto& row:cells)fill(row,row+LEN+1,INF);
    cells[0][0]=0;
    for(int i=0;i<LEN;i++){
        for(int j=max(0,i-band);j<=min(LEN-1,i+band);j++){
            auto v=cells[i][j];uint8_t code=0;
            if(cells[i][j+1]<v){v=cells[i][j+1];code=1;}
            if(cells[i+1][j]<v){v=cells[i+1][j];code=2;}
            cells[i+1][j+1]=v+local(q[i],p[j]);
            if constexpr(Back)(*path)[i][j]=code;
        }
    }
    return cells[LEN][LEN];
}

Field aligned(const Field& q,const Field& target){
    Path path{};
    match<true>(q,target,B,&path);
    Field z{};
    int count[LEN]{};
    int i=LEN-1,j=LEN-1;
    while(i>=0&&j>=0){
        ++count[j];
        for(int c=0;c<DIM;c++)z[j][c]+=q[i][c];
        int action=path[i][j];
        i-=action!=2;j-=action!=1;
    }
    check(i==-1&&j==-1,"alignment");
    for(int t=0;t<LEN;t++){
        check(count[t]>0,"uncovered position");
        for(auto& x:z[t])x=(x<0?-1:1)*((abs(x)+count[t]/2)/count[t]);
    }
    return z;
}

Field six(Field x){
    for(auto& row:x)for(auto& v:row)v*=6;
    return x;
}
void add(Field& dst,const Field& x,int sign=1){
    for(int t=0;t<LEN;t++)for(int c=0;c<DIM;c++)dst[t][c]+=sign*x[t][c];
}
using Reps=array<Bank,3>;
Reps fit(const vector<Field>& z,const Support& ref){
    Reps banks{};
    for(int j=0;j<40;j++){
        const auto& g=ref[j];
        array<Cost,6> sums{};
        for(int a=0;a<6;a++)for(int b=0;b<a;b++){
            Cost d=match(z[g[a]],z[g[b]],B);
            sums[a]+=d;sums[b]+=d;
        }
        int id=g[min_element(sums.begin(),sums.end())-sums.begin()];
        const Field& medoid=z[id];
        banks[2][j]=six(medoid);
        for(int i:g){
            add(banks[0][j],z[i]);
            add(banks[1][j],aligned(z[i],medoid));
        }
    }
    return banks;
}
'''
PAIR = r'''
using DoubleBank=array<Field,80>;
DoubleBank splitfit(const vector<Field>& z,const Support& ref,int method){
    DoubleBank db{};
    for(int j=0;j<40;j++){
        const auto& g=ref[j];
        array<array<Cost,6>,6> ds{};
        for(int a=0;a<6;a++)for(int b=0;b<a;b++)
            ds[a][b]=ds[b][a]=match(z[g[a]],z[g[b]],B);
        int centers[2]{};
        Cost best=INF;
        for(int a=0;a<6;a++)for(int b=a+1;b<6;b++){
            Cost sum=0;
            for(int i=0;i<6;i++)sum+=min(ds[i][a],ds[i][b]);
            if(sum<best){best=sum;centers[0]=a;centers[1]=b;}
        }
        int numbers[2]{};
        for(int i=0;i<6;i++){
            int k=int(ds[i][centers[1]]<ds[i][centers[0]]||i==centers[1]);
            int m=g[centers[k]];
            auto& field=db[2*j+k];
            ++numbers[k];
            add(field,method==0?z[g[i]]:aligned(z[g[i]],z[m]));
        }
        for(int k=0;k<2;k++){
            int n=numbers[k];check(n>0,"empty");
            auto& field=db[2*j+k];
            for(auto& row:field)for(auto& x:row)
                x=(x<0?-1:1)*((6*abs(x)+n/2)/n);
            if(method==2)field=six(z[g[centers[k]]]);
        }
    }
    return db;
}
void run(const string& name,const vector<Pair>& in,const Layout& layout,int mode){
    vector<Field> z;
    for(const auto& x:in)z.push_back(encode(x,mode));
    for(int idx=0;idx<3;idx++){
        auto bank=splitfit(z,layout.ref,idx);
        vector<int> result;
        for(int t:layout.test){
            auto query=six(z[t]);
            Cost win=INF;
            int digit=-1;
            for(int j=0;j<80;j++){
                Cost cost=match(query,bank[j],B);
                if(cost<win){win=cost;digit=j/8;}
            }
            result.push_back(digit);
        }
        emit(name+"."+to_string(mode)+"."+to_string(idx),result);
    }
}
int main(){
    int n=600;
    Layout layout(n,0);
    auto raw=read_rows<Raw>(n);
    
    for(string key:{"raw","smooth","original","0.1B","0.5B","1B"}){
        vector<Pair> in;
        if(key=="raw"||key=="smooth"){
            for(const auto& v:raw)in.push_back(convert(v,key=="smooth"));
        }else in=read_rows<Pair>(n);
        for(int m:{0,3})run(key,in,layout,m);
    }
    check(fgetc(stdin)==EOF,"unused");
}
'''
END = r'''
void run(const string& name,const vector<Pair>& in,const Layout& layout,int mode){
    vector<Field> z;
    for(const auto& x:in)z.push_back(encode(x,mode));
    const auto reps=fit(z,layout.ref);
    for(int idx=0;idx<4;idx++){
        if(mode!=0&&idx!=2)continue;
        const auto& bank=reps[max(0,idx-1)];
        vector<int> result;
        for(int t:layout.test){
            auto query=six(z[t]);
            Cost win=INF;
            int digit=-1;
            for(int j=0;j<40;j++){
                Cost cost=match(query,bank[j],idx==0?0:B);
                if(cost<win){win=cost;digit=j/4;}
            }
            result.push_back(digit);
        }
        emit(name+"."+to_string(mode)+"."+to_string(idx),result);
    }
}
int main(){
    int n=600;
    Layout layout(n,0);
    auto raw=read_rows<Raw>(n);
    reference(raw,layout);
    for(string key:{"raw","smooth","original","0.1B","0.5B","1B"}){
        vector<Pair> in;
        if(key=="raw"||key=="smooth"){
            for(const auto& v:raw)in.push_back(convert(v,key=="smooth"));
        }else in=read_rows<Pair>(n);
        for(int m=0;m<=11;m++)run(key,in,layout,m);
    }
    check(fgetc(stdin)==EOF,"unused");
}
'''
CONTRAST = r'''
Pair adjust(const Pair& x,int mode){
    Pair z=x;
    const double fast=exp(-.75*.91),slow=exp(-.75*.135);
    for(int t=0;t<32;t++)for(int c=0;c<16;c++){
        double a=x[t][c],b=x[t][16+c];
        double pa=t?x[t-1][c]:0,pb=t?x[t-1][16+c]:0;
        double u=(a-fast*pa)/(1-fast);
        double v=(b-slow*pb)/(1-slow);
        double r=u-v;
        if(mode==1)z[t][16+c]=float(b-2*r);
        if(mode==2)z[t][16+c]=float(b+2*r);
        if(mode==3)z[t][16+c]=float(b-8*r);
        if(mode==4)z[t][16+c]=float(b+8*r);
        if(mode==5)z[t][c]=float(a-2*r);
        if(mode==6)z[t][c]=float(a+2*r);
        if(mode==7)z[t][c]=float(a-8*r);
        if(mode==8)z[t][c]=float(a+8*r);
        if(mode==9)z[t][c]=float(u);
        if(mode==10)z[t][c]=float(v);
        if(mode==11)z[t][c]=float(.5*(u+v));
    }
    return z;
}
'''


def grids():
    large = BASE.replace("LEN=16, DIM=32, B=3", "LEN=32, DIM=32, B=5").replace(
        ".5*(double(x[2*t][c])+double(x[2*t+1][c]))", "double(x[t][c])")
    tail = END.replace("if(mode!=0&&idx!=2)continue;", "if(mode!=3&&idx!=2)continue;")
    tail = tail.replace("reference(raw,layout);","").replace(
        "for(int m=0;m<=11;m++)", "for(int m:{0,2,3,7,8,9,11})")
    paired = PAIR.replace("z.push_back(encode(x,mode));",
                          'z.push_back(encode(name=="raw"?x:adjust(x,mode),3));')
    paired = paired.replace("for(int idx=0;idx<3;idx++)","for(int idx=1;idx<=1;idx++)").replace(
        "for(int m:{0,3})","for(int m=0;m<=11;m++)")
    return {"panel1":BASE+END, "panel32":large+tail,
            "panel2med":BASE+PAIR,"epsilon":BASE+CONTRAST+paired}


def main(folder):
    _,_,_,buf = load(folder,False)
    frozen = json.loads((RESEARCH/"PILOTS.json").read_bytes())
    for name,program in grids().items():
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)/"pilot.cpp"
            exe = Path(d)/"pilot"
            with src.open("x") as f:
                f.write(program)
            subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off","-Wall","-Wextra",
                            "-Werror",str(src),"-o",str(exe)], check=True)
            raw = subprocess.check_output([str(exe)],input=buf)
        scored = {}
        for line in raw.decode("ascii").splitlines():
            key,pred = line.split()
            if key in ("nearest","dtw"):
                continue
            need(len(pred)==360,"extent")
            tag = key.rsplit(".",2)[0]
            hit = [int(v)==i//6%10 for i,v in enumerate(pred)]
            scores = [sum(hit[:240]),sum(hit[240:]),sum(hit[240:300]),sum(hit[300:])]
            scored.setdefault(key[len(tag):],[]).append(scores)
        need(scored==frozen[name],"development panel "+name)
        print(name,len(scored))


if __name__ == "__main__":
    import sys
    main(Path(sys.argv[1]))
