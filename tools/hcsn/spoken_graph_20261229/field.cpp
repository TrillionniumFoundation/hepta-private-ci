// Direct writes to a local time axis. All reductions are single-threaded.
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
#include <dlfcn.h>
#include <fstream>
using namespace std;
using Cost = uint64_t;
constexpr int LEN=16, DIM=32, B=3, SCALE=4096;
using V=array<int32_t,DIM>;
using Field=array<V,LEN>;
using Packed=array<array<int16_t,DIM>,LEN>;
using Graph=array<Packed,80>;
static_assert(sizeof(Graph)==81920);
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


enum Mode{Plain, Joint, Inverse, Fast, Slow};
Field encode(Pair x,Mode mode,bool raw){
    // Invert the two linear EMA poles only to construct a contrast.
    // At matched external EMA rates the contrast tends to zero.
    double f=raw?0:exp(-.75*.91),s=raw?0:exp(-.75*.135);
    if(mode==Joint||mode==Inverse){
        for(int t=31;t>=0;t--)for(int c=0;c<16;c++){
            double a=x[t][c],b=x[t][16+c];
            double u=(a-f*(t?x[t-1][c]:0))/(1-f);
            double v=(b-s*(t?x[t-1][c+16]:0))/(1-s);
            x[t][c]=float(mode==Joint?a+2*(u-v):u);
        }
    }
    Field z{};
    double vec[LEN][DIM]{};
    for(int t=0;t<LEN;t++)for(int c=0;c<DIM;c++){
        int k=mode==Fast?c%16:mode==Slow?16+c%16:c;
        vec[t][c]=.5*(double(x[2*t][k])+double(x[2*t+1][k]));
    }
    for(int a=0;a<2;a++){
        double total=0;
        double frame[LEN]{};
        for(int t=0;t<LEN;t++)for(int c=16*a;c<16*a+16;c++){
            double v=vec[t][c];total+=v*v;frame[t]+=v*v;
        }
        check(total>0&&isfinite(total),"arm");
        for(int t=0;t<LEN;t++)for(int c=16*a;c<16*a+16;c++){
            double den=(.125*total+.875*LEN*frame[t]);
            double scale=SCALE;
            double v=vec[t][c]*scale/sqrt(den);
            z[t][c]=int32_t(llround(v));
            check(abs(z[t][c])<=1095,"quantization");
        }
    }
    return z;
}

template<class Row> Cost local(const V& a,const Row& b){
    Cost sum=0;
    for(int c=0;c<DIM;c++){
        const int32_t z=a[c]-b[c];
        sum+=z*z; // |a-b| <= 13140, hence no signed overflow.
    }
    return sum;
}

// Fixed start and end. Break exact path ties by diagonal, then up, then left.
template<bool Back=false,class P>
Cost match(const Field& q,const P& p,int band,Path* path=nullptr){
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

enum Style{Mean, Module, Pairwise};
void write_site(Graph& graph,int site,const vector<Field>& z,const Group& g,Style style){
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
    if(style!=Pairwise){
        best=INF;
        for(int i=0;i<6;i++){
            Cost sum=0;
            for(auto x:ds[i])sum+=x;
            if(sum<best){best=sum;centers[0]=i;}
        }
    }
    int count[2]{};
    Field sums[2]{};
    for(int i=0;i<6;i++){
        int k=int(style==Pairwise&&(ds[i][centers[1]]<ds[i][centers[0]]||i==centers[1]));
        int m=g[centers[k]];
        ++count[k];
        add(sums[k],style==Mean?z[g[i]]:aligned(z[g[i]],z[m]));
    }
    int size=style==Pairwise?2:1;
    for(int k=0;k<size;k++){
        int n=count[k];check(n>=1&&n<=6,"cluster");
        auto& field=graph[size*site+k];
        for(int t=0;t<LEN;t++)for(int c=0;c<DIM;c++){
            int x=sums[k][t][c];
            int out=(x<0?-1:1)*((6*abs(x)+n/2)/n);
            check(abs(out)<=6570,"write range");
            field[t][c]=int16_t(out);
        }
    }
}

void edits(const string& key,const Graph& graph,const vector<Field>& z,const Support& ref){
    Graph test=graph;
    int changed=0;
    for(int j=0;j<40;j++)for(int i=0;i<6;i++){
        auto g=ref[j];
        g[i]=g[(i+1)%6];
        write_site(test,j,z,g,Pairwise);
        for(int k=0;k<80;k++)if(k/2!=j)check(test[k]==graph[k],"protected site");
        changed+=test!=graph;
        write_site(test,j,z,ref[j],Pairwise);
        check(test==graph,"restored site");
    }
    printf("!%s %d\n",key.c_str(),changed);
}

using Drives=uint32_t(*)(const void*,Cost,void*,Cost);
using Distances=array<Cost,40>;
int project(Drives fn,const Distances& d){
    array<Cost,10> score{},minima{};
    check(fn(d.data(),320,score.data(),80)==0,"native drive");
    for(int i=0;i<10;i++)
        minima[i]=*min_element(d.begin()+4*i,d.begin()+4*i+4);
    for(int i=0;i<10;i++){
        Cost rival=INF;
        for(int j=0;j<10;j++)if(j!=i)rival=min(rival,minima[j]);
        Cost mag=max(rival,minima[i])-min(rival,minima[i]);
        Cost bias=Cost(1)<<27;
        const Cost D=36*(Cost(1)<<40);
        Cost q=Cost((__uint128_t(mag)*bias+D/2)/D);
        q=min(bias,q);
        Cost code=rival>=minima[i]?bias+q:bias-q;
        check(score[i]==code,"HIA drive differential");
    }
    return int(max_element(score.begin(),score.end())-score.begin());
}

struct Breakdown{Cost fast=0,slow=0,steps=0,off_axis=0;int ties=0;};
void decompose(Breakdown& out,const Field& q,const Packed& p,int band,Cost score){
    Path path{};
    check(match<true>(q,p,band,&path)==score,"path check");
    Cost a=0,b=0;
    int i=LEN-1,j=LEN-1;
    while(i>=0&&j>=0){
        for(int c=0;c<DIM;c++){
            int v=q[i][c]-p[j][c];
            if(c<16)a+=v*v;else b+=v*v;
        }
        ++out.steps;out.off_axis+=i!=j;
        int act=path[i][j];i-=act!=2;j-=act!=1;
    }
    check(i==-1&&j==-1&&a+b==score,"component sum");
    out.fast+=a;out.slow+=b;
}

void classify(const string& key,const Graph& bank,const vector<Field>& z,
              const Layout& layout,int n,int band,Drives fn){
    Breakdown dis;
    vector<int> pred;
    for(int i:layout.test){
        auto q=six(z[i]);
        Distances d{};
        d.fill(INF);
        Cost best=INF;
        int arg=-1;
        for(int j=0;j<40*n;j++){
            Cost cost=match(q,bank[j],band);
            d[j/n]=min(d[j/n],cost);
            if(cost<best){best=cost;arg=j;}
        }
        int winner=arg/(4*n);
        decompose(dis,q,bank[arg],band,best);
        for(auto& x:d){
            check(x<=31*32*Cost(13140)*13140,"residual bound");
            x*=65536;
        }
        dis.ties+=project(fn,d)!=winner;
        pred.push_back(winner);
    }
    emit(key,pred);
    printf("@%s %llu %llu %llu %llu %d\n",key.c_str(),(unsigned long long)dis.fast,
           (unsigned long long)dis.slow,(unsigned long long)dis.steps,
           (unsigned long long)dis.off_axis,dis.ties);
}

void panel(const string& tag,const string& arm,const vector<Pair>& input,const Layout& layout,
           Mode mode,Style style,Drives fn){
    string key=tag+"."+arm;
    vector<Field> z;
    for(const auto& x:input)z.push_back(encode(x,mode,tag=="raw"));
    Graph bank{};
    for(int j=0;j<40;j++)write_site(bank,j,z,layout.ref[j],style);
    int n=style==Pairwise?2:1;
    if(mode==Joint){
        edits(key,bank,z,layout.ref);
        string filename=key+".rows";
        const char* ptr=reinterpret_cast<const char*>(bank.data());
        ofstream out(filename,ios::binary);
        out.write(ptr,sizeof(bank));out.close();check(bool(out),"weight write");
        Graph verify{};
        ifstream in(filename,ios::binary);
        in.read(reinterpret_cast<char*>(verify.data()),sizeof(verify));
        check(bool(in)&&in.peek()==EOF&&verify==bank,"weight readback");
        classify(key,verify,z,layout,n,B,fn);
    }else{
        if(style==Mean)classify(tag+".flat",bank,z,layout,n,0,fn);
        classify(key,bank,z,layout,n,B,fn);
    }
}

int main(int argc,char** argv){
    check(argc==4,"arguments");
    int n=stoi(argv[1]),fold=stoi(argv[2]);
    check((n==600&&fold==0)||(n==720&&fold>=0&&fold<3),"split");
    void* module=dlopen(argv[3],RTLD_LOCAL|RTLD_NOW);
    check(module!=nullptr,"native module");
    Drives fn=reinterpret_cast<Drives>(dlsym(module,"distance_drives"));
    check(fn!=nullptr,"native export");
    Layout layout(n,fold);
    auto raw=read_rows<Raw>(n);
    reference(raw,layout);
    for(string tag:{"raw","smooth","original","0.1B","0.5B","1B"}){
        vector<Pair> input;
        if(tag=="raw"||tag=="smooth"){
            for(const auto& v:raw)input.push_back(convert(v,tag=="smooth"));
        }else input=read_rows<Pair>(n);
        panel(tag,"mean",input,layout,Plain,Mean,fn);
        panel(tag,"aligned",input,layout,Plain,Module,fn);
        panel(tag,"dual",input,layout,Plain,Pairwise,fn);
        panel(tag,"joint",input,layout,Joint,Pairwise,fn);
        if(tag!="raw"){
            panel(tag,"inverse",input,layout,Inverse,Pairwise,fn);
            panel(tag,"fast",input,layout,Fast,Pairwise,fn);
            panel(tag,"slow",input,layout,Slow,Pairwise,fn);
        }
    }
    check(fgetc(stdin)==EOF,"trailing input");
    return 0;
}
