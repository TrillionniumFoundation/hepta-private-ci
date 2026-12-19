#include <moments.cpp>
extern "C" void rectangle(const int32_t* cache, int row, double* out) {
    for (int j=0;j<P;j++) out[j]=cache[L.rank(row,j)];
}
