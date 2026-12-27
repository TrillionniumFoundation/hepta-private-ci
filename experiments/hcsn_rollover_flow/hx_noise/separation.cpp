// Fixed-parameter controls for the nonlinear restoring channel.
// Both high and low conclusions cover all measurable drifts in the box.
#define HX_INCLUDE_ONLY
#include "noise.cpp"

void retune(bool matched,bool removed){
    precalc();
    const I factor=matched?I(1):rational(16285,10000)/g;
    I A=Eq.eval(b,0)/B;
    I stiffness=matched?1+c*A/(1+A):I(1);
    for(auto& e:table){
        // Stored k coefficients represent (G(x)-G(b))/scale. Rescaling g
        // changes both equations while keeping the equilibrium centered.
        auto change=[&](Values& a,int n,I center){
            if(removed){
                I lin=(n==0?b-center:n==1?I(-1):I(0));
                a.f=stiffness*lin-factor*scale*a.k/eps;
            }else{
                a.f=a.f-(factor-1)*scale*a.k/eps;
            }
            a.k=factor*a.k;
        };
        for(int n=0;n<=ord;n++){
            if(n<ord)change(e.c[n],n,e.center);
            change(e.full[n],n,e.center+sym(rational(1,2*cache_scale)));
        }
    }
    Values v=val(b,1);
    I trace=v.f-eps;
    I det=-v.f*eps-v.k*scale;
    check((matched||!removed)?trace.u<0:trace.l>0,"trace");
    check(det.l>0&&(4*det-trace*trace).l>0,"focus");
    cout<<"{\"matched_control\":"<<matched<<",\"control_active\":"<<removed
        <<",\"gain\":"<<show(g*factor)<<",\"control_stiffness\":"<<show(stiffness)
        <<",\"trace\":"<<show(trace)<<",\"det\":"<<show(det)<<"}"<<endl;
}
I write_pulse(I M){
    return dec(70)*powi(M,8)/(powi(dec(19),8)+powi(M,8));
}
void quiet(I d){
    I limit=dec(5),t=0;
    int n=0;
    while(d.u>limit.l){
        check(n<160,"quiet turn limit");
        bool broad=d.u>dec(18).u;
        Turn v=circuit(0,d,true,false,broad);
        if(!broad)v.time=quiet_duration(v.radius);
        print(++n,"quiet",v);
        check(v.lx.l>0&&v.upper.u<d.l,"quiet progress");
        t=t+v.time;d=v.upper;
    }
    Turn v=circuit(0,I(limit.u,limit.u),true);
    v.time=quiet_duration(v.radius);
    print(n,"quiet invariant",v);
    check(v.upper.u<limit.l,"quiet invariant");
    I target=rational(55,10000);
    check((v.hx-b-target).u<0&&(v.lx-b+target).l>0,"quiet read amplitude");
    I write=write_pulse(target+dec(10));
    check(write.u<dec(18).l&&t.u<3433*unit,"quiet relay");
    cout<<"{\"quiet_duration\":"<<show(t)<<",\"low_write_upper\":"<<show(write)<<"}"<<endl;
}
void firing(I lo,I hi,I left,I right){
    I t=0;
    int n=0;
    do{
        check(n<20,"firing turn limit");
        Turn v=circuit(lo,hi);
        print(++n,"approach",v);
        lo=v.lower;hi=v.upper;t=t+v.time;
    }while(lo.l<=left.u||hi.u>=right.l);
    Turn v=circuit(I(left.l,left.l),I(right.u,right.u),false,true);
    check(v.lower.l>left.u&&v.upper.u<right.l,"firing invariant");
    print(n,"firing invariant",v);
    I rms=pairs(v,join(dec(16300),dec(16700)));
    I write=write_pulse(I(rms.l,rms.l)-dec(10));
    check(rms.l>dec(32).u&&write.l>dec(50).u&&t.u<3433*unit,"firing relay");
    cout<<"{\"firing_duration\":"<<show(t)<<",\"high_write_lower\":"<<show(write)<<"}"<<endl;
}
// Replace the aggregate-risk response by its affine tangent at b.
// Verify one common quadratic form for the entire equity stiffness range.
void tangent_risk(){
    prepare();
    Field at_b(b,1);
    I u=-at_b.G[1]/eps;
    I t=dec(153),s=dec(996),lambda=dec(3);
    I small=s-t,large=1+t;
    check(small.l>0,"positive P");
    for(I K:{I(1),rational(5,4)}){
        I c1=u-K,c2=-eps*u/scale;
        I m11=-2*(c1+t*c2)-lambda;
        I m12=-(scale-eps*t+t*c1+s*c2);
        I m22=-2*(t*scale-eps*s)-lambda;
        I md=m11*m22-m12*m12;
        check(m11.l>0&&md.l>0,"common quadratic form");
        cout<<"{\"risk_tangent\":"<<show(u)<<",\"K\":"<<show(K)
            <<",\"positive_minor\":"<<show(m11)<<",\"positive_det\":"<<show(md)<<"}"<<endl;
    }
    I rate=rational(13,10000);
    I force=rational(152,100000000);
    check((lambda/(2*large)).l>rate.u&&root(2*large).u*disturbance.u<force.l*unit,
          "Lyapunov decay constants");
    I polynomial=1,term=1;
    for(int j=1;j<=4;j++){term=term*(rate*3433)/j;polynomial=polynomial+term;}
    check(polynomial.l>40*unit,"exponential");
    I bound=(dec(90)/40+force/rate)/root(small);
    check(bound.u<dec(4).l,"risk control quiet amplitude");
    cout<<"{\"risk_control_amplitude\":"<<show(bound)<<"}"<<endl;
}
int main(){
    disturbance=rational(1,1000000);
    floor_radius=dec(1);
    tangent_risk();
    retune(false,false);
    quiet(dec(18));
    firing(dec(50),dec(70),rational(4113,100000),rational(4119,100000));
    retune(false,true);
    firing(dec(18),dec(18),rational(4313,100000),rational(4320,100000));
    retune(true,true);
    firing(rational(3555,100000),rational(3565,100000),rational(4159,100000),rational(4165,100000));
    retune(true,false);
    quiet(rational(3565,100000));
    firing(dec(50),dec(70),rational(4010,100000),rational(4015,100000));
}
