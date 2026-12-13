// Sign certificate for exact feedback endpoints with the specified main parameters.
#define main() hx_original_decl(); [[maybe_unused]] static void hx_original_main()
#include "../theory/proof.cpp"
#undef main
#include <string>
using std::cout;
using std::endl;

const I rho0=r-delta, q1=q-rho0;
const I w1=C/q1, D1=(p-w1)*exp_small(-q1);
const I L1=(1-tax)*C+p-w1-D1, S1=C+p-w1-D1;
const I t0=k0(hq,z);  // m=1
const I n0=L/eta+D*k0(a,z)+w*t0;
const I n1=L1/(eta-1)+D1*k0(a+1,z)+w1*t0;
const I dm=s2*(1+hq+a)/2+k0(hq,hq);
const I c0=S/(hq-a)+D*k0(a,hq)+w*k0(hq,hq);
const I c1=S1/(hq-a-1)+D1*k0(a+1,hq)+w1*k0(hq,hq);

void pos(I v,const char* s){check(v.l>0,s);}
struct Terms{I A,H,Hx,F,Fx;};
// At neural x=b=.05, H=m_D/b_contract and F=M_infty/(L b_contract).
Terms terms(I k,I d,I alpha){
    auto fa=hit(a), fb=hit(a+1), fh=hit(hq);
    Series A{},M{};
    M[0]=M[1]=alpha;
    I j=w*d-alpha+k*w1;
    check((d*D).mag()<unit && (k*D1).mag()<unit && j.mag()<unit,"normalized forcing envelope");
    I fx=1;
    for(int n=0;n<=N-2;n++){
        I loss=d*D*fa[n]+k*D1*fb[n]+j*fh[n];
        I fe=(delta-k*L1)*fx-(n?I(0):d*L)-loss;
        I fm=(n?I(0):d*S)+k*S1*fx+loss;
        A[n+2]=(2*(r*A[n]-fe)/s2-2*a*(n+1)*A[n+1])/((n+1)*(n+2));
        M[n+2]=(2*(q*M[n]-fm)/s2-2*a*(n+1)*M[n+1])/((n+1)*(n+2));
        fx=fx/(n+1);
    }
    Polynomial eq,debt;
    eq.init(A);debt.init(M);
    I fp=k*S1*exp_small(b)/q1;
    return {eq.eval(b,0),debt.eval(b,0),debt.eval(b,1),d*S/q+fp,fp};
}
I mix(I x,I y,I z){return x+z*(y-x);}
void activation(I d0,I mu,I aa,I ac,I limit){
    Terms x=terms(0,d0,aa),y=terms(limit,d0-mu*limit,aa+ac*limit);
    I tr0=-(1+c*x.A/(1+x.A))+g*(x.Hx*x.F-x.H*x.Fx)/(x.F*x.F)-eps;
    check(tr0.u<0,"stable baseline");
    for(I tau:{I(0),tr0}){
        I A1=y.A-x.A,H1=y.H-x.H,Hx1=y.Hx-x.Hx,F1=y.F-x.F,Fx1=y.Fx-x.Fx;
        I first,last,mind,maxd;
        constexpr int count=256;
        for(int i=-2;i<count;i++){
            I z=i<0?I(i+2):join(rational(i,count),rational(i+1,count));
            I A=mix(x.A,y.A,z), H=mix(x.H,y.H,z), Hx=mix(x.Hx,y.Hx,z);
            I F=mix(x.F,y.F,z), Fx=mix(x.Fx,y.Fx,z);
            I J=Hx*F-H*Fx, J1=Hx1*F+Hx*F1-H1*Fx-H*Fx1;
            pos(A,"equity");pos(F,"no-default normalization");pos(J,"negative risk slope");
            I K=1+c*A/(1+A)+eps+tau;
            I K1=c*A1/((1+A)*(1+A));
            I G=K*F*F/J;
            if(i==-2){first=G;continue;}
            if(i==-1){last=G;continue;}
            I deriv=((K1*F*F+2*K*F*F1)-G*J1)/(J*limit);
            pos(deriv,"strictly increasing gain");
            if(i==0||deriv.l<mind.l)mind=deriv;
            if(i==0||deriv.u>maxd.u)maxd=deriv;
        }
        cout<<"{\"target_trace\":"<<show(tau)<<",\"gain_min\":"<<show(first)
            <<",\"gain_max\":"<<show(last)<<",\"derivative_enclosure\":"<<show(join(mind,maxd))
            <<",\"subintervals\":"<<count<<"}"<<endl;
    }
}
void certify(bool dual){
    I u0=dual?c0/dm:I(0);
    I uc=dual?c1/dm:I(0);
    I alpha_fixed=dual?I(0):dec(600);
    I denom=n0-t0*u0;
    pos(denom,"positive intercept");
    I d0=(delta/(eta-1)+t0*alpha_fixed)/denom;
    I mu=(n1-t0*uc)/denom;
    I aa=u0*d0+alpha_fixed;
    I ac=uc-u0*mu;
    pos(d0,"positive initial divisor");
    pos(mu-1,"threshold monotonicity");
    I cap=d0/mu;
    I slope=p*(mu-1)+ac;
    pos(slope,"decreasing terminal loss");
    I limit=(p*d0-aa)/slope;
    pos(limit,"positive risk limit");
    pos(dual?cap-limit:limit-cap,"order of thresholds");
    cout<<"{\"dual\":"<<dual<<",\"intercept\":"<<show(denom)
        <<",\"d0\":"<<show(d0)<<",\"mu\":"<<show(mu)<<",\"alpha0\":"<<show(aa)
        <<",\"dalpha\":"<<show(ac)<<",\"cap\":"<<show(cap)
        <<",\"terminal_zero\":"<<show(limit)<<"}"<<endl;
    for(int i=0;i<=1;i++){
        I k=i?cap:I(0), d=i?I(0):d0;
        I alpha=aa+ac*k;
        I terminal=(d+k)*p-alpha;
        I rate=q*(w*d-alpha+k*w1)+rho0*k*(p-w1);
        I growth=delta-k*L1;
        I stop=(d+k)*(p+(1-tax)*C)-alpha-delta;
        I pressure_slope=q1*alpha-k*S1;
        I pressure_stop=(d+k)*(p+C)-alpha-q1*alpha;
        pos(alpha,"alpha positive");pos(1-alpha,"alpha below one");
        pos(rate,"all vintage loss kernels decrease before maturity");
        pos(growth,"equity tail");pos(stop,"equity stopping sign");
        pos(i&&dual?-terminal:terminal,"terminal sign");
        if(dual){
            pos(pressure_slope,"aggregate gap tail");
            pos(pressure_stop,"aggregate stopping sign");
        }
        cout<<"{\"dual\":"<<dual<<",\"endpoint\":"<<i
            <<",\"alpha\":"<<show(alpha)<<",\"time\":"<<show(rate)
            <<",\"equity_growth\":"<<show(growth)<<",\"equity_stop\":"<<show(stop)
            <<",\"terminal\":"<<show(terminal);
        if(dual)cout<<",\"gap_growth\":"<<show(pressure_slope)
                    <<",\"gap_stop\":"<<show(pressure_stop);
        cout<<"}"<<endl;
    }
    if(dual)activation(d0,mu,aa,ac,limit);
}
int main(){
    pos(q1,"asset adjusted discount");
    pos(w1-p,"negative D1");
    pos(rho0,"positive relative drift");
    pos(dm,"aggregate denominator");
    pos(eta-1,"integrability equity");
    pos(hq-a-1,"integrability debt");
    certify(false);certify(true);
}
