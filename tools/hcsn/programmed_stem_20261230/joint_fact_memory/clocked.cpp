// Extra synchronous wall-clock check, outside the frozen ABI benchmark.
#include "cores.cpp"
#include <chrono>
using fun=u(*)(const void*,std::size_t,const void*,std::size_t,void*,std::size_t);
extern "C" u clocked(int mode,fun program,const void *w,const byte *bytes,int n,
                     const int *lengths,int stories,u *answers){
    if(n<1||stories<1||mode<0||mode>6)return 0;
    std::vector<Event> events(n);
    std::memcpy(events.data(),bytes,sizeof(Event)*n);
    int top=0,total=0;
    for(int j=0;j<stories;j++){
        const int m=lengths[j];
        if(m<1||m>4096||m>n-total)return 0;
        total+=m;top=std::max(top,m);
    }
    if(total!=n)return 0;
    const int slots=(mode==5?70:72);
    std::vector<u> buf(slots+top);
    const auto start=std::chrono::steady_clock::now();
    int ix=0;
    for(int j=0;j<stories;j++){
        const int m=lengths[j];
        if(mode<5){
            Counts counts;
            if(contest(mode,events.data()+ix,m,answers+ix,&counts)!=0)return 0;
        }else{
            std::fill_n(buf.data(),slots+m,0);
            if(program(w,8280,events.data()+ix,m*8,buf.data(),(slots+m)*8))return 0;
            std::copy_n(buf.data()+slots,m,answers+ix);
        }
        ix+=m;
    }
    const auto elapsed=std::chrono::steady_clock::now()-start;
    return std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count();
}
