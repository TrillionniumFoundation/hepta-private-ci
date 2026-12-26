// Observable-code generator. One state per device, no cross-device state in a transition.
#include <cstdint>

extern "C" int generate(int rows, int n, std::uint64_t den, const std::uint64_t* cdf,
                        const std::int32_t* profiles, const std::int32_t* teachers,
                        const std::uint64_t* uniforms, std::uint8_t* output, std::int32_t* next) {
    if (rows<1 || rows>100000 || n<1 || n>512 || den==0) return 1;
    for (int j=0;j<rows;j++) {
        int actor=teachers[j];
        if (actor<0 || actor>=132 || profiles[j]<0 || profiles[j]>=288) return 2;
        const auto* law=cdf+profiles[j]*132*4;
        for (int t=0;t<n;t++) {
            const auto u=uniforms[j*n+t];
            if (u>=den) return 3;
            const auto* row=law+4*actor;
            const int code=int(u>=row[0])+int(u>=row[1])+int(u>=row[2])+int(u>=row[3]);
            output[j*n+t]=std::uint8_t(code);
            actor=(actor+1+(code==4?6:code))%132;
        }
        next[j]=actor;
    }
    return 0;
}
