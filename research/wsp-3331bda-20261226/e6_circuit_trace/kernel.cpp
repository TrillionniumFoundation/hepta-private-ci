// Integer sparse filtering and continuous leave-one-out profiling.
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <vector>
using namespace std;
using I=int64_t;
using W=__int128;
constexpr int S=49,K=12;
constexpr I U=I(1)<<S;
static_assert((W(-3)>>1)==-2);
I anchor[4*(1<<K)+1],w[48][85],v[4][48],d[4];
struct Point{
    I x[85],h[48],z[4];
    W pre[48];
    I lo=0,hi=0,mid=0;
};
void require(bool x){if(!x)abort();}
I get(I maxabs){I x=0;require(bool(cin>>x));require(-maxabs<=x&&x<=maxabs);return x;}
I product(I x,I y){return I((W(x)*y)>>S);}
I positive(I x){
    require(0<=x&&x<=4*U);
    int n=int((x+(U>>(K+1)))>>(S-K));
    I r=x-I(n)*(U>>K),t=anchor[n],a=product(t,t);
    I y=t+product(U-a,product(r,U+product(r,-t+product(r,a-U/3))));
    require(abs(y)<=U);
    return y;
}
I activation(I x){
    I a=abs(x);
    require(a<=8*U);
    I y;
    if(a<=4*U)y=positive(a);
    else{
        I t=positive(a/2);
        y=I((W(2)*t*U)/(U+product(t,t)));
    }
    require(abs(y)<=U+2);
    return x<0?-y:y;
}
struct Fit{
    double loss=numeric_limits<double>::infinity(),a=0.,b=0.;
    int bridge=-1,col=-1,removed=-1;
};
void solve(const vector<Point>& points,int bridge,Fit& best){
    int m=int(points.size());
    require(m>=5&&m<=48);
    constexpr double scale=1./double(U);
    double y[48],x[48],sy=0,syy=0;
    I u[48],l[48];
    for(int i=0;i<m;i++){
        const auto& p=points[i];
        l[i]=32*(p.lo-p.z[3]);
        u[i]=32*(p.hi-p.z[3]);
        y[i]=double(p.mid-p.z[3])*scale;
        sy+=y[i];syy+=y[i]*y[i];
    }
    for(int j=0;j<48;j++){
        // At least one of the first two rows is good.
        for(I a=-8;a<=8;a++){
            if(a==0&&j!=0)continue;
            I seenlow=1,seenhigh=0;
            for(int e=0;e<2;e++){
                I base=a*points[e].h[j];
                I low=max<I>(-8,-((base-l[e])>>S));
                I high=min<I>(8,(u[e]-base)>>S);
                for(I b=low;b<=high;b++){
                    if(seenlow<=b&&b<=seenhigh)continue;
                    int failed=0;
                    for(int i=0;i<m&&failed<=1;i++){
                        I q=a*points[i].h[j]+b*U;
                        failed+=int(q<l[i]||q>u[i]);
                    }
                    if(failed<=1)cout<<"g "<<bridge<<" "<<j<<" "<<a<<" "<<b<<"\n";
                }
                seenlow=low;seenhigh=high;
            }
        }
        double sx=0,sxx=0,sxy=0;
        for(int i=0;i<m;i++){
            x[i]=double(points[i].h[j])*scale;
            sx+=x[i];sxx+=x[i]*x[i];sxy+=x[i]*y[i];
        }
        for(int i=0;i<m;i++){
            double n=m-1,h=sx-x[i],r=sy-y[i];
            double A=sxx-x[i]*x[i]-h*h/n;
            double B=sxy-x[i]*y[i]-h*r/n;
            double D=syy-y[i]*y[i]-r*r/n;
            double a=A>1.e-14?B/A:0,b=(r-h*a)/n;
            double rss=D-2*a*B+a*a*A;
            if(rss<best.loss)best={rss,a,b,bridge,j,i};
        }
    }
}
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int mode=get(1),n=get(128);
    require(n>0&&(mode==0||mode==1));
    for(auto& a:anchor)a=get(U);
    I b[48];
    for(auto& line:w)for(auto& a:line)a=get(U);
    for(auto& a:b)a=get(U);
    for(auto& line:v)for(auto& a:line)a=get(2*U);
    for(auto& a:d)a=get(2*U);
    vector<Point> points(n);
    for(auto& p:points){
        for(auto& a:p.x)a=get(U);
        for(int j=0;j<48;j++){
            W s=W(b[j])*U;
            for(int k=0;k<85;k++)s+=W(w[j][k])*p.x[k];
            p.pre[j]=s;
        }
        if(!mode){
            p.lo=get(64*U);p.hi=get(64*U);p.mid=get(64*U);
        }
    }
    int count=get(3571);
    require(count>=1);
    for(int c=0;c<count;c++){
        int i=get(84),k=get(84);
        require(0<=i&&i<=k);
        for(auto& p:points){
            I dist=p.x[k]-p.x[i];
            for(int j=0;j<48;j++){
                W a=p.pre[j]+W(w[j][i]-w[j][k])*dist;
                p.h[j]=activation(I(a>>S));
            }
            for(int a=mode?0:3;a<=3;a++){
                W sum=0;
                for(int j=0;j<48;j++)sum+=W(v[a][j])*p.h[j];
                p.z[a]=d[a]+I(sum>>S);
                require(abs(p.z[a])<48*U);
            }
            if(mode){
                cout.write(reinterpret_cast<char*>(p.h),sizeof p.h);
                cout.write(reinterpret_cast<char*>(p.z),sizeof p.z);
            }
        }
        if(!mode){
            Fit best;
            solve(points,c,best);
            cout<<setprecision(17)<<"l "<<best.bridge<<" "<<best.col<<" "<<best.a<<" "
                 <<best.b<<" "<<best.loss<<" "<<best.removed<<"\n";
        }
    }
}
