// Validated crossing signs for the dual-contact HCSN oscillator.
// Compile with C++17 and GMP. All branch decisions use scaled integers.
#include <gmpxx.h>
#include <algorithm>
#include <array>
#include <iostream>
#include <vector>
#include <stdexcept>
using Z=mpz_class;
constexpr unsigned bits=176;
constexpr int N=102, J=11;
const Z unit=Z(1)<<bits;

void check(bool ok,const char* message) {
    if (!ok) throw std::runtime_error(message);
}
Z down(const Z& n,const Z& d) {
    check(d>0,"nonpositive divisor");
    Z out;
    mpz_fdiv_q(out.get_mpz_t(),n.get_mpz_t(),d.get_mpz_t());
    return out;
}
struct I {
    Z l,u;
    I(long n=0):l(unit*n),u(l){}
    I(Z a,Z b):l(a),u(b){check(l<=u,"empty interval");}
    Z mag()const{return std::max(Z(-l),u);}
    I center()const {Z c=(l+u)>>1;return {c,c};}
    I pad(Z e)const{return {l-e,u+e};}
    bool within(I p)const{return l>p.l && u<p.u;}
};
I operator-(const I& a){return {-a.u,-a.l};}
I operator+(const I& a,const I& b){return {a.l+b.l,a.u+b.u};}
I operator-(const I& a,const I& b){return {a.l-b.u,a.u-b.l};}
I operator*(const I& a,const I& b){
    Z x=a.l*b.l, y=a.l*b.u, z=a.u*b.l, w=a.u*b.u;
    Z lo=std::min(std::min(x,y),std::min(z,w));
    Z hi=std::max(std::max(x,y),std::max(z,w));
    return {lo>>bits,-((-hi)>>bits)};
}
I operator/(const I& a,const I& b){
    check(b.l>0 || b.u<0,"zero divisor");
    if (b.u<0) return (-a)/(-b);
    return {down(a.l*unit,a.l<0 ? b.l:b.u),-down(-a.u*unit,a.u<0 ? b.u:b.l)};
}
I join(I a,I b){return {std::min(a.l,b.l),std::max(a.u,b.u)};}
I root(I a){
    check(a.l>=0,"negative radicand");
    Z l=a.l*unit,u=a.u*unit;
    return {sqrt(l),Z(sqrt(u))+1};
}
I powi(I a,int n){I p=1;for(int k=0;k<n;k++)p=p*a;return p;}
I rational(long n,long d){return I(n)/I(d);}
I sym(I z){return {-z.mag(),z.mag()};}
I atan_small(long d){
    I s=0,x=rational(1,d),p=x;
    for(int j=0;j<52;j++){s=s+p/(2*j+1);p=-p*x*x;}
    return s+sym(p);
}
const I pi=16*atan_small(5)-4*atan_small(239);
const I cphi=1/root(2*pi);
I exp_small(I x){
    check(x.mag()<=unit,"large exponential");
    I s=1,u=1;
    for(int i=1;i<=48;i++){u=u*x/i;s=s+u;}
    return s+sym(3*u/49);
}
I normal(I x){
    check(x.mag()<=unit,"large normal argument");
    I s=0,t=x;
    for(int j=0;j<48;j++) {s=s+t/(2*j+1);t=-t*x*x/(2*(j+1));}
    return rational(1,2)+cphi*(s+sym(3*t));
}
I dec(long k){return rational(k,1000);}
const I r=dec(80),delta=dec(20),sigma=dec(230),q=dec(115),tax=dec(270);
const I C=dec(6390),p=dec(61680),w=C/q,D=(p-w)*exp_small(-q);
const I L=(1-tax)*C+p-w-D,S=C+p-w-D;
const I s2=sigma*sigma,a=(r-delta)/s2-rational(1,2);
const I z=root(a*a+2*r/s2), hq=root(a*a+2*q/s2);
const I eta=z-a, b=dec(50), g=dec(1620), eps=dec(30), c=dec(250);

I k0(I y,I l){
    I result=0;
    for(I s:{y,-y}){
        if ((s-l).l<=0 && (s-l).u>=0){
            check(s.l==hq.l&&s.u==hq.u&&l.l==hq.l&&l.u==hq.u,"unexpected coalescence");
            result=result-s*s2*normal(-s*sigma)+sigma*cphi*exp_small(-s*s*s2/2);
        }else{
            result=result+(normal(-s*sigma)-exp_small((l*l-s*s)*s2/2)*normal(-l*sigma))/(l-s);
        }
    }
    return result;
}
const I s0=(S/(hq-a)+D*k0(a,hq)+w*k0(hq,hq))/(s2*(1+hq+a)/2+k0(hq,hq));
const I B=(L/eta+D*k0(a,z)+(w-s0)*k0(hq,z))*(eta-1)/delta;
const I Minf=S/q;
using Series=std::array<I,N+1>;
using Jet=std::array<I,J+1>;
Series hit(I y){
    Series f{},v{},wgt{};
    for(I s:{y,-y}){
        v[0]=normal(-s*sigma);
        wgt[0]=cphi*exp_small(-s*s*s2/2)/sigma;
        for(int i=0;i<N;i++){
            v[i+1]=((s-a)*v[i]-wgt[i])/(i+1);
            wgt[i+1]=(-a*wgt[i]-(i?wgt[i-1]/s2:I(0)))/(i+1);
        }
        for(int i=0;i<=N;i++)f[i]=f[i]+v[i];
    }
    return f;
}
struct Polynomial{
    Series deriv[J+1];
    I tail[J+1];
    void init(Series p){
        deriv[0]=p;
        for(int j=1;j<=J;j++)for(int i=j;i<=N;i++)
            deriv[j][i-j]=deriv[j-1][i-j+1]*(i-j+1)/j;
        for(int j=0;j<=J;j++){
            Z bin;
            mpz_bin_uiui(bin.get_mpz_t(),N+1,j);
            Z num=Z("20000000000000000")*bin*unit;
            Z den; mpz_ui_pow_ui(den.get_mpz_t(),3,N+1-j);
            tail[j]=sym(I(0).pad(down(num,den)+1));
        }
    }
    I eval(I x,int j)const{
        check(x.mag()<=unit/3,"outside Taylor disc");
        I y=deriv[j][N-j];
        for(int i=N-j-1;i>=0;i--)y=y*x+deriv[j][i];
        return y+tail[j];
    }
} Eq,Mp,Mn;
void prepare(){
    check((s0-54).l>0&&(55-s0).l>0&&(B-57).l>0&&(58-B).l>0,"unexpected match");
    check((w-s0).l>0&&(p-s0).l>0&&(B-s0).l>0&&(p-s0+(1-tax)*C-delta*B).l>0
          &&(p-s0+C-(q-r+delta)*s0).l>0,"contact inadmissible");
    Series F=hit(a),G=hit(hq),E{},M{},stop{};
    M[0]=M[1]=s0;
    I e=1;
    for(int i=0;i<=N;i++){
        stop[i]=s0*e;
        if(i+2<=N){
            I d=(i?I(0):w+D)-D*F[i]-(w-s0)*G[i];
            I fe=delta*B*e+d-(i?I(0):(1-tax)*C+p);
            I fm=(i?I(0):C+p)-d;
            E[i+2]=(2*(r*E[i]-fe)/s2-2*a*(i+1)*E[i+1])/((i+1)*(i+2));
            M[i+2]=(2*(q*M[i]-fm)/s2-2*a*(i+1)*M[i+1])/((i+1)*(i+2));
        }
        e=e/(i+1);
    }
    Eq.init(E);Mp.init(M);Mn.init(stop);
}
struct Field{
    Jet F,G;
    Field(I x,int n){
        Jet K{},U{};
        for(int j=0;j<=n;j++){
            I A=0,M=0;
            if(x.l>=0){
                A=Eq.eval(x,j)/B; M=Mp.eval(x,j);
            }else if(x.u<=0){
                M=Mn.eval(x,j);
            }else{
                check(n<=1,"higher derivatives over contact");
                I xp(0,x.u),xm(x.l,0);
                A=join(0,Eq.eval(xp,j)/B);
                M=join(Mp.eval(xp,j),Mn.eval(xm,j));
            }
            I one=j?0:1;
            U[j]=one+A;
            I numerator=c*A;
            for(int k=1;k<=j;k++) numerator=numerator-U[k]*(K[j-k]-(j==k?1:0));
            K[j]=one+numerator/U[0];
            I R=one-M/Minf;
            F[j]=-K[j]*(x-b)-(j?K[j-1]:I(0))-g*R;
            G[j]=eps*g*R;
        }
    }
};
struct Box{I x,h;};
Box operator+(Box A,Box B){return {A.x+B.x,A.h+B.h};}
Box operator*(I a,Box B){return {a*B.x,a*B.h};}
Box field(Box s){
    Field p(s.x,0);
    return {p.F[0]+s.h,p.G[0]-eps*s.h};
}
// Coefficients of the time Taylor polynomial of the exact solution.
Box coeff(const Field& f,I start_h,I dt,int order,bool remainder){
    Jet x{},h{};
    h[0]=start_h;
    Jet power[J+1]{};
    power[0][0]=1;
    for(int i=0;i<order;i++){
        if(i)power[1][i]=x[i];
        for(int k=2;k<=i;k++){
            for(int l=1;l<=i-k+1;l++)power[k][i]=power[k][i]+x[l]*power[k-1][i-l];
        }
        I dx=h[i],dh=-eps*h[i];
        for(int k=0;k<=i;k++){
            dx=dx+f.F[k]*power[k][i];
            dh=dh+f.G[k]*power[k][i];
        }
        x[i+1]=dx/(i+1);h[i+1]=dh/(i+1);
    }
    if(remainder)return powi(dt,order)*Box{x[order],h[order]};
    Box step{0,0};
    for(int i=order;i>=1;i--)step=dt*(step+Box{x[i],h[i]});
    return step;
}
// Centered inclusion using the variational equation on the step enclosure.
Box perturb(const Field& f,I dt,Box err){
    I L=join(I(0).pad(f.F[1].mag()+unit),I(0).pad(f.G[1].mag()+eps.mag()));
    I z=dt*I(0,L.mag());
    check(z.u<unit/2,"large variational step");
    Box sum{(1+dt*f.F[1])*err.x+dt*err.h,dt*f.G[1]*err.x+(1-eps*dt)*err.h};
    Box next=err;
    I fact=1;
    for(int j=1;j<=9;j++){
        next=(dt/j)*Box{f.F[1]*next.x+next.h,f.G[1]*next.x-eps*next.h};
        if(j>1)sum=sum+next;
        fact=fact*z/j;
    }
    I tail=sym(2*fact*z/10*join(err.x,err.h));
    return {sum.x+tail,sum.h+tail};
}
std::string show(I x){
    // Decimal endpoints are rounded outwards by integer floor/ceil.
    const Z k("1000000000000000");
    Z l=down(x.l*k,unit),u=-down(-x.u*k,unit);
    return "["+l.get_str()+","+u.get_str()+"]";
}
void trajectory(int id,I d,I next_bound=0){
    bool tube=(id==6||id==9);
    bool coarse=(id<4);
    std::vector<std::pair<I,I>> path;
    I divergence=0,div_return=0;
    Field near_b(b,1);
    I h0=-near_b.F[0];
    I hstart=h0+d;
    Box state{b,hstart};
    int mode=0,steps=0,crosssteps=0;
    if(id==10){
        state.x=b+dec(90);
        mode=1;
    }
    I time=0;
    const I maxdt=rational(1,coarse?16:32),mindt=rational(1,coarse?16384:(tube?1L<<10:1L<<22));
    I minx=b,maxx=b,ret_h=0,ret_t=0;
    bool hit=false,axis=false;
    I axis_j=0;
    while((time-200).u<0&&steps<20000){
        Box vel=field(state);
        I dt=maxdt;
        Box W;
        while(true){
            I clock(0,dt.u);
            W={state.x.pad((dt*vel.x).mag()*2+unit/1000000000000L),
               state.h.pad((dt*vel.h).mag()*2+unit/1000000000000L)};
            for(int k=0;k<5;k++){
                Box V=state+clock*field(W);
                if(V.x.within(W.x)&&V.h.within(W.h))break;
                W={V.x.pad((V.x.u-V.x.l)/8+100),V.h.pad((V.h.u-V.h.l)/8+100)};
            }
            Box V=state+clock*field(W);
            bool good=V.x.within(W.x)&&V.h.within(W.h);
            bool smooth=W.x.l>=0||W.x.u<=0;
            bool section=(V.x-b).l<=0&&(V.x-b).u>=0;
            if(good&&(smooth||dt.u<=mindt.u)&&(!section||dt.u<=unit/((tube||coarse)?1L<<12:1L<<20))){
                W=V;
                break;
            }
            dt=dt/2;
            check(dt.l>unit/(1L<<32),"step collapsed");
        }
        bool smooth=W.x.l>=0||W.x.u<=0;
        int order=smooth?J:2;
        if(!smooth)crosssteps++;
        Box center{state.x.center(),state.h.center()};
        Field point(center.x,order-2);
        Field full(W.x,order-1);
        if(smooth){
            I dx=W.x-center.x;
            full.F[1]=point.F[1]+2*full.F[2]*dx;
            full.G[1]=point.G[1]+2*full.G[2]*dx;
            full.F[0]=point.F[0]+full.F[1]*dx;
            full.G[0]=point.G[0]+full.G[1]*dx;
        }
        Box rem=coeff(full,W.h,dt,order,true);
        Box variation=perturb(full,dt,{state.x-center.x,state.h-center.h});
        state=center+coeff(point,center.h,dt,order-1,false)+rem+variation;
        check(state.x.l>=W.x.l-(unit/100000)&&state.x.u<=W.x.u+(unit/100000),"unexpected enclosure");
        if(W.x.l<minx.l)minx=W.x;
        if(W.x.u>maxx.u)maxx=W.x;
        I side=W.x-b;
        path.push_back({join(time,time+dt),side});
        I step_div=dt*(full.F[1]-eps);
        if((W.h-h0).l<=0&&(W.h-h0).u>=0&&side.u>=0){
            check(side.l>0,"ambiguous horizontal crossing");
            axis_j=axis?join(axis_j,side):side;
            axis=true;
        }
        if(side.l<=0&&side.u>=0){
            I speed=full.F[0]+W.h;
            if(mode==0){
                check(speed.l>0,"initial transversality");
            }else if(mode==1){
                check(speed.u<0,"downward transversality");
            }else{
                check(speed.l>0,"upward transversality");
                I dh=full.G[0]-eps*W.h;
                I section_value=state.h-hstart-(state.x-b)*dh/speed;
                ret_h=hit?join(ret_h,section_value):section_value;
                ret_t=hit?join(ret_t,join(time,time+dt)):join(time,time+dt);
                I sub=divergence+join(0,step_div);
                div_return=hit?join(div_return,sub):sub;
                hit=true;
            }
        }else if(mode==0&&side.l>0)mode=1;
        else if(mode==1&&side.u<0)mode=2;
        else if(mode==2&&side.l>0){
            check(hit&&axis,"no crossing captured");
            if(id==0)check((axis_j-dec(18)).l>0,"inner write failed");
            if(id==2)check((axis_j-dec(50)).u<0,"outer write failed");
            if(id==0)check((minx-dec(32)).l>0&&(maxx-rational(696,10000)).u<0,"Dulac band");
            if(id>=10){
                check((d+ret_h-next_bound).u<0,"return chain upper bound");
            }else if(!tube){
                bool negative=(id==0||id==3||id==5||id==7);
                check(negative?ret_h.u<0:ret_h.l>0,"wrong return sign");
            }
            bool inner=(id<2||(id>=7&&id<=9));
            check(inner?minx.l>0:minx.u<0,"wrong x-minimum sign");
            if(id==6)check((axis_j-dec(50)).u<0,"high write overlaps outer orbit");
            if(tube){
                check(inner?div_return.l>0:div_return.u<0,"wrong divergence sign");
                check((d+ret_h).l>0,"positive return required");
            }
            if(coarse){
                I final_d=d+ret_h;
                check((id==0?final_d.l>0:id==1?(final_d-dec(20)).u<0:
                       id==2?(final_d-dec(56)).u<0:(final_d-dec(57)).l>0),"overlap");
            }
            I bound=100;
            long pairs=0;
            if(id==6){
                I delay=join(dec(17900),dec(18100));
                check(ret_t.l>delay.u,"more than one wrap");
                for(auto& v:path){
                    I target=v.first+delay;
                    for(auto& w:path){
                        for(auto& offset:{I(0),ret_t}){
                            I wtime=w.first+offset;
                            if(wtime.l>target.u||target.l>wtime.u)continue;
                            I ms=(v.second*v.second+w.second*w.second)/2;
                            if(ms.l<bound.l)bound=ms;
                            pairs++;
                        }
                    }
                }
                check(pairs>0&&bound.l>(dec(35)*dec(35)).u,"phase gap");
            }
            std::cout<<"{\"row\":"<<id<<",\"steps\":"<<steps<<",\"contact_steps\":"<<crosssteps
                     <<",\"offset\":"<<show(d)<<",\"return_time\":"<<show(ret_t)
                     <<",\"return_minus_start\":"<<show(ret_h)<<",\"lowest_x_box\":"<<show(minx)
                     <<",\"highest_x_box\":"<<show(maxx)<<",\"horizontal_positive_offset\":"<<show(axis_j)
                     <<",\"divergence_integral\":"<<show(div_return);
            if(id==6)std::cout<<",\"pairs\":"<<pairs<<",\"least_ms_box\":"<<show(bound);
            std::cout<<"}"<<std::endl;
            return;
        }
        divergence=divergence+step_div;
        time=time+dt;
        steps++;
    }
    throw std::runtime_error("no return");
}
void dulac(){
    const int n=1024;
    I upper=-100;
    for(int j=0;j<n;j++){
        I l=dec(32)+rational(j*376L,n*10000L);
        I r=dec(32)+rational((j+1)*376L,n*10000L);
        I box=join(l,r);
        I center=box.center();
        Field point(center,1),whole(box,2);
        I d=point.F[1]-eps-243*(eps*point.F[0]+point.G[0]);
        I friction=eps-point.F[1]-2*whole.F[2]*(box-center);
        check(friction.mag()<dec(200).l,"rotation bound");
        if(box.l<=rational(505,10000).u&&box.u>=rational(495,10000).l)
            check(friction.l>0,"positive inner damping");
        I dp=2*whole.F[2]-243*(eps*whole.F[1]+whole.G[1]);
        I v=d+dp*(box-center);
        if(v.u>upper.u)upper=v;
    }
    check((upper+rational(64,100000)).u<0,"Dulac sign failure");
    std::cout<<"{\"dulac_subintervals\":"<<n<<",\"max_dulac_box\":"<<show(upper)<<"}"<<std::endl;
}
int main(){
    prepare();
    Field eq(b,1);
    check((eq.F[1]-eps).u<0,"unstable equilibrium");
    check(((eq.F[1]-eps)*(eq.F[1]-eps)+4*(eps*eq.F[1]+eq.G[1])).u<0,
          "not a stable focus");
    dulac();
    trajectory(0,rational(44,10000));
    trajectory(1,rational(153,10000));
    trajectory(2,dec(30));
    trajectory(3,dec(75));
    I lo=rational(60194374604000L,1000000000000000L);
    I hi=rational(60194374634000L,1000000000000000L);
    trajectory(4,lo);
    trajectory(5,hi);
    trajectory(6,join(lo,hi));
    I inner_lo=rational(15176562593000L,1000000000000000L);
    I inner_hi=rational(15176562624000L,1000000000000000L);
    trajectory(7,inner_lo);
    trajectory(8,inner_hi);
    trajectory(9,join(inner_lo,inner_hi));
    I chain[]={I(0),dec(130),rational(60261,1000000),rational(6019504,100000000),
               rational(60194382,1000000000),rational(6019437470L,100000000000L),hi};
    for(int i=0;i<6;i++)trajectory(10+i,chain[i],chain[i+1]);
}
