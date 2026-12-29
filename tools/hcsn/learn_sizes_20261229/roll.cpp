// Restore a cyclically shifted F32 component and its row-specific F64 term.
// An independent check compares every tensor to the original decoder.
#include <cstddef>
#include <cstring>

extern "C" void substitute(float* dst,const float* src,const double* extra,
                           int n,int row_offset,int col_offset) {
    for (int i=0;i<n;++i) {
        const float* in=src+((i+row_offset)%n)*n;
        float* out=dst+i*n;
        int left=n-col_offset;
        if(!extra) {
            std::memcpy(out,in+col_offset,left*sizeof(float));
            std::memcpy(out+left,in,col_offset*sizeof(float));
        } else {
            const double* terms=extra+(i%8)*n;
            for(int k=0;k<left;++k) out[k]=float(double(in[k+col_offset])+terms[k]);
            for(int k=left;k<n;++k) out[k]=float(double(in[k-left])+terms[k]);
        }
    }
}
