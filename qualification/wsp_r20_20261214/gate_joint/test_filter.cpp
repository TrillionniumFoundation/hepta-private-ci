// Test hook for the same terminal-box filter. It exposes only a rejection reason.
#include "dual.cpp"
extern "C" int test_box(const Z* data,const Z* rows,int mode,int window,int guard,const Z* params){
    Joint solver{};
    solver.mode=mode;solver.window=window;solver.require_likelihood=guard;
    solver.build(data,rows);
    return solver.filter({params[0],params[1],params[2],1,1,mode?1:0});
}
