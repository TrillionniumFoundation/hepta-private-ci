// Additive verification for FAST.md. Requires verified proof.cpp first.
// Import the integer interval machinery without invoking the standalone CLI.
// The leading int in "int main()" belongs to an unused declaration. The
// original block is parsed as a void function, without main's implicit return.
#define main() baseline_cli_declaration(); [[maybe_unused]] static void baseline_cli()
#include "proof.cpp"
#undef main

struct Result{ I dnext,xmin,xmax,down_h; };

// mode=1 starts at the right horizontal ray, mode=0 at an upward section.
// For the high-state comparison only integrate through the first descent.
Result one(I d,bool stop=false,bool horizontal=false){
    const I h0=-Field(b,1).F[0];
    Box y{horizontal?b+dec(90):b,h0+d};
    int phase=horizontal?1:0;
    I lo=y.x,hi=y.x,down_h=0,next=0;
    bool down_seen=false,up_seen=false;
    for(int step=0;step<4000;step++){
        I dt=stop?rational(1,16):rational(1,4);
        Box w;
        const Box f=field(y);
        for(;;){
            I clock(0,dt.u);
            w={y.x.pad(2*(dt*f.x).mag()+unit/1000000000000L),
               y.h.pad(2*(dt*f.h).mag()+unit/1000000000000L)};
            for(int j=0;j<6;j++){
                Box t=y+clock*field(w);
                if(t.x.within(w.x)&&t.h.within(w.h))break;
                w={t.x.pad((t.x.u-t.x.l)/4+100),t.h.pad((t.h.u-t.h.l)/4+100)};
            }
            Box v=y+clock*field(w);
            bool section=(v.x-b).l<=0&&(v.x-b).u>=0;
            if(v.x.within(w.x)&&v.h.within(w.h)&&v.x.l>0&&(!section||dt.u<=unit/4096)){
                w=v;
                break;
            }
            dt=dt/2;
            check(dt.l>unit/(1L<<22),"step width");
        }
        Box mid{y.x.center(),y.h.center()};
        Field pt(mid.x,J-2),full(w.x,J-1);
        const I dx=w.x-mid.x;
        full.F[1]=pt.F[1]+2*full.F[2]*dx;
        full.G[1]=pt.G[1]+2*full.G[2]*dx;
        full.F[0]=pt.F[0]+full.F[1]*dx;
        full.G[0]=pt.G[0]+full.G[1]*dx;
        Box tail=coeff(full,w.h,dt,J,true);
        Box trans=perturb(full,dt,{y.x-mid.x,y.h-mid.h});
        y=mid+coeff(pt,mid.h,dt,J-1,false)+tail+trans;
        if(w.x.l<lo.l)lo=w.x;
        if(w.x.u>hi.u)hi=w.x;
        const I side=w.x-b;
        if(side.l<=0&&side.u>=0){
            I speed=full.F[0]+w.h;
            check(phase==1?speed.u<0:speed.l>0,"transversality");
            I hit=y.h-(y.x-b)*(full.G[0]-eps*w.h)/speed;
            if(phase==1){
                down_h=down_seen?join(down_h,hit):hit;
                down_seen=true;
            }else if(phase==2){
                next=up_seen?join(next,hit-h0):hit-h0;
                up_seen=true;
            }
        }else if(phase==0&&side.l>0)phase=1;
        else if(phase==1&&side.u<0){
            check(down_seen,"missing descending section");
            if(stop)return {0,lo,hi,down_h};
            phase=2;
        }else if(phase==2&&side.l>0){
            check(up_seen&&next.l>0&&(d-next).l>0,"missing return or failed contraction");
            return {next,lo,hi,down_h};
        }
    }
    throw std::runtime_error("step count");
}

int main(){
    prepare();
    // At the endpoints, row 0 of proof.cpp encloses the full initial region.
    const I omega=root(eps);
    const I h0=-Field(b,1).F[0];
    I damp=eps-Field(b,1).F[1];
    for(int k=0;k<256;k++){
        I box=join(dec(32)+rational(38*k,256000),dec(32)+rational(38*(k+1),256000));
        check((2*Field(box,2).F[2]).mag()<=dec(8500).l,"damping derivative");
    }
    // Separate signed extrema of a linear damping term, integrated over a turn.
    auto duration=[&](I dx){
        I range=damp+dec(8500)*sym(dx);
        I t=2*pi/omega;
        for(Z z:{Z(-range.l),range.u}){
            if(z>0){
                I a(z,z);
                check((omega-a/2).l>0,"rotation");
                t=t+a/(omega*(omega-a/2));
            }
        }
        return t;
    };
    I t=duration(dec(20));
    I d=rational(44,10000);
    int turns=0;
    while(d.u>rational(86,1000000).l){
        check(turns<45,"too many turns");
        Result v=one(d);
        check((v.xmin-dec(32)).l>0&&(v.xmax-dec(70)).u<0,"low write region");
        I tau=duration(join(v.xmin,v.xmax)-b);
        t=t+tau;
        std::cout<<"{\"turn\":"<<++turns<<",\"offset\":"<<show(d)<<",\"next\":"<<show(v.dnext)
                 <<",\"turn_upper\":"<<show(tau)<<",\"elapsed_upper\":"<<show(t)<<"}"<<std::endl;
        d=I(v.dnext.u,v.dnext.u);
    }
    check((d*d-eps*powi(rational(5,10000),2)).u<0,"inner energy");
    check((t-1238).u<0,"low target");
    I hd=one(0,true,true).down_h;
    I vd=one(dec(130),true).down_h;
    check((hd-dec(117)).l>0&&(vd-dec(117)).l>0,"high state descent");
    // The certified outer cycle crosses both edges of this strip.
    const I drift=eps*dec(123);
    // Integral |h+eps*x|' bounds the duration of the parts outside the strip.
    I high=6*62+(h0+eps*dec(90)-dec(117)+2*(h0+dec(130)-dec(117))
                  +9*(h0+rational(60261,1000000)-dec(117)))/drift;
    check((high-613).u<0,"high target");
    std::cout<<"{\"horizontal_descent\":"<<show(hd)<<",\"vertical_descent\":"<<show(vd)
             <<",\"low_upper\":"<<show(t)<<",\"high_upper\":"<<show(high)<<"}"<<std::endl;
}

