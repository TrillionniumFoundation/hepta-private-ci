// Enclose a cascade driven by the instantaneous scalar quote, with no reset.
#define HX_REPRICE_LIB
#include "transport.cpp"

int main(){
    initialize();
    I box=dec(330), htop=dec(600), k=5, ratio=dec(2400), rate=dec(11);
    I active_l=-dec(180), active_r=dec(220);
    I floor=-dec(200), roof=dec(240);
    I dx=0, dh=0, fast=0, slow=0, rate_x=0, rate_h=0;
    for(int i=-660;i<660;i++){
        I x=join(rational(i,2000),rational(i+1,2000));
        Repriced v(x,2);
        check(v.F[0].mag()<unit && (2*v.F[2]).mag()<20*unit &&
              (2*v.G[2]/eps).mag()<20*unit,"calibration curvature");
        I dh0=v.G[0]/eps;
        check(dh0.l>0 && dh0.u<htop.l,"slow strip");
        I r_fast=v.F[1]-k*exp_small(x-b)+ratio;
        I r_slow=I(0,v.G[1].mag())/ratio-eps;
        check((r_fast+rate).u<0 && (r_slow+rate).u<0,"noncontracting");
        dx=join(dx,v.F[1]);dh=join(dh,v.G[1]);
        fast=join(fast,dh0);slow=join(slow,exp_small(x-b));
        rate_x=i==-660?r_fast:join(rate_x,r_fast);
        rate_h=i==-660?r_slow:join(rate_h,r_slow);
    }
    check((exp_small(-dec(230))-exp_small(-dec(250))).l>dec(15).u &&
          (exp_small(dec(190))-exp_small(dec(170))).l>dec(15).u,"clipping shoulder");
    I xl=Repriced(-box,0).F[0]+k*(exp_small(floor-b)-exp_small(-box-b));
    I xr=Repriced(box,0).F[0]+htop+k*(exp_small(roof-b)-exp_small(box-b));
    check(xl.l>0&&xr.u<0,"fast strip");
    cout<<"{\"dx\":"<<show(dx)<<",\"dh\":"<<show(dh)<<",\"slow_hull_with_zero\":"<<show(fast)
        <<",\"exp_hull_with_zero\":"<<show(slow)<<",\"lower\":"<<show(xl)<<",\"upper\":"<<show(xr)
        <<",\"rx\":"<<show(rate_x)<<",\"rh\":"<<show(rate_h)<<"}"<<endl;
    // Bound the norm max(|x|, |h|/2.4) in a directed cascade.
    I fan=rational(36,5),lip=I(0,slow.mag()),limit=rational(2,10000);
    check((rate_x+rate+k*lip/fan).u<0,"chain gain");
    check((limit*(I(0,dx.mag())+ratio+2*k*lip)-dec(4)).u<0,"direction");
    check(exp_small(dec(990)).l>rational(26,10).u,"time bound");
    check((powi(exp_small(dec(990)),9)-3300).l>0,"first time");
    check((powi(exp_small(dec(990)),2)-fan).l>0,"next time");
    // One additional source edge at 5,9,..., with matched total delay.
    I ku=12,noise=rational(1,1000000),cap=30*noise,lambda=rational(55,10000);
    I scale_h=dec(1800),jump=rational(3,2),weight=rational(1,10);
    I worst=powi(jump,3),slope=exp_small(-box-b);
    check((weight*worst*lip-slope/jump).u<0,"nonlinear return weight");
    I fast_margin=ku*(1-1/jump)*slope-I(dx.u,dx.u)-scale_h-ku*noise/cap;
    I slow_margin=eps-I(0,dh.mag())/scale_h;
    check(fast_margin.l>lambda.u&&slow_margin.l>lambda.u,"uniform bound");
    check((cap*powi(exp_small(rational(19*55,100*11)),11)-2*box).l>0,"settling");
    I maxerr=cap*worst;
    I velocity=(I(0,dx.mag())+scale_h+2*ku*lip)*maxerr+ku*noise;
    check((velocity-dec(4)).u<0&&(maxerr-dec(5)).u<0,"fixed band crossing");
    cout<<"{\"anchored_fast\":"<<show(fast_margin)<<",\"anchored_slow\":"<<show(slow_margin)
        <<",\"state\":"<<show(maxerr)<<",\"velocity\":"<<show(velocity)
        <<",\"down_time\":"<<show(maxerr/rational(42,10000))
        <<",\"up_time\":"<<show(maxerr/dec(36))<<"}"<<endl;
    disturbance=rational(10,1000000);
    I left=rational(3955,100000),right=rational(3985,100000);
    auto high=circuit(I(left.l,left.l),I(right.u,right.u),false,true);
    check(high.lower.l>left.u&&high.upper.u<right.l,"not invariant");
    check(high.lx.l>active_l.u&&high.hx.u<active_r.l,"clipping");
    print(1,"active",high);
    I qspeed=0;
    for(auto win:high.windows)qspeed=join(qspeed,exp_small(win.x)*win.dx);
    cout<<"{\"normalized_quote_velocity\":"<<show(qspeed)<<"}"<<endl;
    check(exp_small(box-b).u-exp_small(-box-b).l<(noise*1048576).l,"19 bits");
    check(exp_small(box-b).l-exp_small(-box-b).u>(noise*524288).u,"18 bits");
    for(int mill:{1,2,3,4,5,6,7,8,9,10}){
        I band=dec(mill), below=0,above=0;
        int down_count=0,up_count=0;
        bool deep=false;
        for(const auto& window:high.windows){
            I x=b+window.x;
            if(x.u<(-band).l)deep=true;
            if(x.l>band.u||x.u<(-band).l)continue;
            if(window.sector<5)below=down_count++?join(below,window.dx):window.dx;
            else above=up_count++?join(above,window.dx):window.dx;
        }
        check(deep&&up_count&&down_count,"empty crossing");
        if(mill==5){
            check((below+rational(42,10000)).u<0&&(above-dec(36)).l>0,"transverse band");
        }
        cout<<"{\"width\":"<<show(band)<<",\"down\":"<<show(below)<<",\"up\":"<<show(above)<<"}"<<endl;
    }
}
