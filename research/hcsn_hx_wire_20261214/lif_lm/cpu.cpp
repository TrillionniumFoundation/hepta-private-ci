// Deterministic host emulation. Each CUDA barrier suspends one lane.
#include <array>
#include <cmath>
#include <coroutine>
#include <cstdlib>
#include <utility>
struct Lane {
    struct promise_type {
        Lane get_return_object() {
            return Lane{std::coroutine_handle<promise_type>::from_promise(*this)};
        }
        std::suspend_always initial_suspend() noexcept {return {};}
        std::suspend_always final_suspend() noexcept {return {};}
        void unhandled_exception() {std::abort();}
        void return_void() {}
    };
    std::coroutine_handle<promise_type> handle{};
};
struct Id {int x;};
static Id threadIdx, blockIdx;
#define __shared__ static
#define __forceinline__ inline
#define __device__
#define __launch_bounds__(x)
#define __syncthreads() co_await std::suspend_always{}
#include "kernel.inc"

template<typename Fn>
void launch(Fn callback) {
    std::array<Lane,WIDTH*PARTS> lanes;
    for (auto &lane : lanes) lane = callback();
    for (;;) {
        int completed = 0;
        for (int i = 0; i < int(lanes.size()); ++i) {
            threadIdx.x = i;
            lanes[i].handle.resume();
            completed += int(lanes[i].handle.done());
        }
        if (!completed) continue;
        if (completed != int(lanes.size())) std::abort();
        for (auto &lane : lanes) lane.handle.destroy();
        break;
    }
}

extern "C" void replay(const R* x, const R* w, const R* wt, const R* dz, R* z, R* tape,
                       R* du, int n, int t) {
    for (blockIdx.x = 0; blockIdx.x < n; ++blockIdx.x) {
        launch([&](){return forward_lif(x,w,z,tape,t);});
        launch([&](){return backward_lif(dz,wt,tape,du,t);});
    }
}
