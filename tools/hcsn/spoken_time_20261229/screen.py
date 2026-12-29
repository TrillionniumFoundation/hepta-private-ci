"""Regenerate each exploratory grid. These choices saw the 720 development results."""
import io
import contextlib
import sys
import subprocess
import tempfile
from run import HERE, DOC, signals, need, json, Path

SIMPLE = r'''void predictions(const string& key,const vector<Track>& z,int width,int num,int den,int type){
    constexpr int K=6;
    array<array<string,K>,3> result;
    for(int t=0;t<N;t++){
        Scores all{};
        const Track& q=z[(t/6)*12+t%6+6];
        for(int j=0;j<N;j++){
            auto& v=z[(j/6)*12+j%6];
            U d=type==1?align_cost<1>(q,v,width,num,den):
                type==2?align_cost<2>(q,v,width,num,den):align_cost(q,v,width,num,den);
            all[j]={d,j};
        }
        for(int fold=0;fold<3;fold++){
            Pool pool{};
            int counts[10]{};
            for(auto v:all){
                int c=(v.id/6)%10;
                if(v.id/120!=fold)pool[c][counts[c]++]=v;
            }
            U scores[10][K]{};
            for(int digit=0;digit<10;digit++){
                auto& p=pool[digit];
                sort(p.begin(),p.end());
                U a=p[0].d,b=p[1].d,c=p[2].d;
                U other=INF;
                for(auto item:p)if(item.id/60!=p[0].id/60){other=item.d;break;}
                scores[digit][0]=a;
                scores[digit][1]=a+b;
                scores[digit][2]=a+b+c;
                scores[digit][3]=3*a+other;
                scores[digit][4]=a+other;
                scores[digit][5]=2*a+b+other;
            }
            for(int i=0;i<K;i++){
                int win=0;
                for(int c=1;c<10;c++)if(scores[c][i]<scores[win][i])win=c;
                result[fold][i].push_back('0'+win);
            }
        }
    }
    for(int i=0;i<K;i++)printf("%s.%d %s %s %s\n",key.c_str(),i,
        result[0][i].c_str(),result[1][i].c_str(),result[2][i].c_str());
}
'''
CALIBRATED = r'''
struct Adj{int alpha,beta,kind;};
using Matrix=array<array<U,N>,N>;
using Bias=array<int64_t,N>;
struct Radius{U same,next,bad,foreign;};
using RSet=array<Radius,N>;
RSet calibration(const Matrix& m,int fold){
    RSet radii{};
    for(int i=0;i<N;i++)if(i/120!=fold){
        vector<U> within,other,bad,all;
        for(int j=0;j<N;j++)if(i!=j&&j/120!=fold){
            bool label=(i/6)%10==(j/6)%10,speaker=(i/60)==(j/60);
            if(label&&speaker)within.push_back(m[i][j]);
            if(label&&!speaker)other.push_back(m[i][j]);
            if(!label&&!speaker)bad.push_back(m[i][j]);
            if(!speaker)all.push_back(m[i][j]);
        }
        auto med3=[](vector<U>& z){sort(z.begin(),z.end());return z[2];};
        radii[i]={med3(within),med3(other),med3(bad),med3(all)};
    }
    return radii;
}

int64_t offset(const Radius& r,Adj a){
    int64_t own=r.same,near=r.next,notme=r.bad,other=r.foreign;
    switch(a.kind){
        case 0:return a.alpha*own+a.beta*near;
        case 1:return a.alpha*near+a.beta*notme;
        case 2:return a.alpha*own+a.beta*notme;
        case 3:return a.alpha*own+a.beta*other;
        default:throw runtime_error("field");
    }
}

using Triple=array<string,3>;
vector<Triple> decode(const Matrix& m,const Matrix& q,const vector<Adj>& shifts){
    constexpr int K=6;
    vector<Triple> predictions(K*shifts.size());
    for(int fold=0;fold<3;fold++){
        RSet radii=calibration(m,fold);
        for(size_t index=0;index<shifts.size();index++){
            Bias bias{};
            for(int j=0;j<N;j++)if(j/120!=fold)bias[j]=offset(radii[j],shifts[index]);
            int64_t lo=*min_element(bias.begin(),bias.end());
            for(int t=0;t<N;t++){
                array<array<Dist,3>,10> top{};
                for(auto& row:top)for(auto& x:row)x.d=INF;
                for(int j=0;j<N;j++)if(j/120!=fold){
                    U d=4*q[t][j]+U(bias[j]-lo);
                    auto& row=top[(j/6)%10];
                    Dist e{d,j};
                    for(int k=0;k<3;k++)if(e<row[k])swap(e,row[k]);
                }
                U eval[10][K]{};
                for(int digit=0;digit<10;digit++){
                    auto& p=top[digit];
                    U a=p[0].d,b=p[1].d,c=p[2].d;
                    U other=INF;
                    for(int s=0;s<6;s++)if(s/2!=fold&&s!=p[0].id/60)
                        for(int j=(s*10+digit)*6;j<(s*10+digit+1)*6;j++)
                            other=min(other,4*q[t][j]+U(bias[j]-lo));
                    eval[digit][0]=a;
                    eval[digit][1]=a+b;
                    eval[digit][2]=a+b+c;
                    eval[digit][3]=3*a+other;
                    eval[digit][4]=a+other;
                    eval[digit][5]=2*a+b+other;
                }
                for(int k=0;k<K;k++){
                    int best=0;
                    for(int c=1;c<10;c++)if(eval[c][k]<eval[best][k])best=c;
                    predictions[index*K+k][fold].push_back(char('0'+best));
                }
            }
        }
    }
    return predictions;
}

void distances(const vector<Track>& z,Matrix& m,Matrix& q,int width,int num,int den,int type){
    auto at=[&](int i,int j){
        const auto& x=z[i];
        const auto& y=z[(j/6)*12+j%6];
        return type==1?align_cost<1>(x,y,width,num,den):
               type==2?align_cost<2>(x,y,width,num,den):align_cost(x,y,width,num,den);
    };
    for(int i=0;i<N;i++)for(int j=0;j<N;j++){
        if(j<i)m[i][j]=m[j][i]=at((i/6)*12+i%6,j);
        q[i][j]=at((i/6)*12+i%6+6,j);
    }
}
'''
MAIN = {
    "scan1":r'''
int main(){
    auto x=read_input<X>();
    auto z=read_input<S>();
    vector<S> sm;
    for(const auto& a:x)sm.push_back(smooth(a));
    for(int mode=0;mode<16;mode++){
        for(int side=0;side<2;side++){
            if(side==0&&(mode==6||mode==7||mode==8||mode==9||mode==12||mode==13))continue;
            if(side==1&&(mode==0||mode==1||mode>=14))continue;
            vector<Track> v;
            for(int t=0;t<720;t++)v.push_back(convert(x[t],side?z[t]:sm[t],mode,.75));
            predictions(to_string(mode)+(side?"h":"e"),v,5,1,2,0);
        }
    }
    return 0;
}
''',
    "scan2":r'''
int main(){
    auto x=read_input<X>();
    auto z=read_input<S>();
    vector<S> sm;
    for(const auto& a:x)sm.push_back(smooth(a));
    for(int mode=16;mode<37;mode++){
        for(int side=1;side<2;side++){
            if(side==0&&(mode==6||mode==7||mode==8||mode==9||mode==12||mode==13))continue;

            vector<Track> v;
            for(int t=0;t<720;t++)v.push_back(convert(x[t],side?z[t]:sm[t],mode,.75));
            predictions(to_string(mode)+(side?"h":"e"),v,5,1,2,0);
        }
    }
    return 0;
}
''',
    "scan3":r'''
int main(){
    auto x=read_input<X>();auto z=read_input<S>();
    vector<S> sm;
    for(const auto& a:x)sm.push_back(smooth(a));
    vector<Adj> shifts={{0,0,0},{1,0,0},{-1,0,0},{2,0,0},{-2,0,0},{0,1,0},{0,-1,0},
                       {1,-1,0},{-1,1,0},{1,-1,1},{2,-2,1},{0,-1,1},{0,-2,1},
                       {1,-1,2},{2,-2,2},{0,-1,3},{1,-1,3},{-1,-1,3},{-1,-1,0}};
    for(int mode:{0,1,3,7,8,10,15,16,19,22,28}){
        vector<Track> v;
        for(int t=0;t<720;t++)v.push_back(convert(x[t],(mode==3||mode==10||mode==15)?sm[t]:z[t],mode,.75));
        Matrix m{},q{};
        distances(v,m,q,5,1,2,0);
        auto out=decode(m,q,shifts);
        int k=0;
        for(auto& p:out)printf("%d.%d %s %s %s\n",mode,k++,p[0].c_str(),p[1].c_str(),p[2].c_str());
    }
}
''',
    "scan4b":r'''
int main(){
    auto x=read_input<X>();auto z=read_input<S>();
    vector<S> sm;
    for(const auto& a:x)sm.push_back(smooth(a));
    vector<Adj> shifts={{0,0,0},{0,-1,0},{0,-1,3},{2,-2,2}};
    for(int mode:{1,7,8,10,15,22,28}){
      for(int style=0;style<4;style++){
        vector<Track> v;
        for(int t=0;t<720;t++)v.push_back(convert(x[t],(mode==3||mode==10||mode==15)?sm[t]:z[t],mode,style==3?.95:.75));
        Matrix m{},q{};
        distances(v,m,q,style==2?9:5,1,2,style==0?1:style==1?2:0);
        auto out=decode(m,q,shifts);
        int k=0;
        for(auto& p:out)printf("%d.%d %s %s %s\n",mode*10+style,k++,p[0].c_str(),p[1].c_str(),p[2].c_str());
    }
    }
}
''',
    "scan5":r'''
int main(){
    auto x=read_input<X>();auto z=read_input<S>();
    vector<S> sm;
    for(const auto& a:x)sm.push_back(smooth(a));
    vector<Adj> shifts={{0,-1,0},{0,-1,3},{0,0,0}};
    for(int mode:{0,1,28,37,38,39,40,41,42,43,44}){
      for(int side=0;side<2;side++){
        if((!side&&mode==40)||(side&&mode<2))continue;
        vector<Track> v;
        for(int t=0;t<720;t++)v.push_back(convert(x[t],side?z[t]:sm[t],mode,.75));
        Matrix m{},q{};
        distances(v,m,q,9,1,2,0);
        auto out=decode(m,q,shifts);
        int k=0;
        for(auto& p:out)printf("%d.%d %s %s %s\n",mode*10+side,k++,p[0].c_str(),p[1].c_str(),p[2].c_str());
    }
    }
}
'''
}


def summarize(scan, lines):
    truth = [str(i//6%10) for i in range(360)]
    grid = {}
    for line in lines:
        label,*p = line.split()
        need(len(p)==3 and all(len(t)==360 for t in p),"query count")
        same = [sum(row[i]==truth[i] for i in range(360) if i//120!=j) for j,row in enumerate(p)]
        held = [sum(p[s//2][i]==truth[i] for i in range(60*s,60*s+60)) for s in range(6)]
        mode,index = label.rsplit(".",1)
        grid.setdefault(mode,[]).append((sum(held),sum(same),int(index),held,same))
    simple = scan in ("scan1","scan2")
    for key,items in grid.items():
        if simple:
            print(key," ".join("%s/%s"%(a,b) for a,b,_,_,_ in items),
                  "top",max((a,b,c) for a,b,i,c,w in items)[2])
        elif scan=="scan5":
            print(key," ".join("%s/%s"%(items[i][0],items[i][1]) for i in (4,5,10,11,16)),
                  "speakers",items[4][3],items[4][4])
        else:
            print(key," ".join("%s/%s/%s"%(a,b,c) for a,b,c,_,_ in sorted(items,reverse=True)[:5]),
                  "top",max(items)[3:])
    if simple or scan=="scan5":
        return
    print("overall")
    def rank(i):
        return (sum(row[i][0] for row in grid.values()),sum(row[i][1] for row in grid.values()))
    for j in sorted(range(len(items)),key=rank,reverse=True)[:5]:
        print(j," ".join("%s/%s"%(row[j][0],row[j][1]) for row in grid.values()))


def main():
    reference = json.loads((DOC.parent/"hcsn_spoken_time_20261229"/"SCREEN.json").read_bytes())
    full = signals(Path(sys.argv[1]))
    unit = 720*32*16*4
    payload = full[:unit] + full[3*unit:5*unit]  # front and 0.1B only
    selected = sys.argv[2:] or list(MAIN)
    head = (HERE/"support.cpp").read_text().split("using D40=")[0].replace("norm)<=832","norm)<=4096")
    for name in selected:
        body = SIMPLE if name in ("scan1","scan2") else CALIBRATED
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)/"screen.cpp"
            exe = Path(d)/"screen"
            with src.open("x") as stream:
                stream.write(head + body + MAIN[name])
            subprocess.run(["g++","-O3","-Wall","-Wextra","-Werror","-std=c++17",
                            "-ffp-contract=off",str(src),"-o",str(exe)],check=True)
            output = subprocess.check_output([str(exe)],input=payload).decode().splitlines()
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            summarize(name,output)
        need(text.getvalue().splitlines()==reference[name],name)
        print(name,len(output))


if __name__=="__main__":
    main()
