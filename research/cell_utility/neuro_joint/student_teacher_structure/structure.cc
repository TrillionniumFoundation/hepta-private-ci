// Count the probability mass of every balanced allocation and each person's type.
// All inputs are nonnegative likelihoods, normalized by a common scale per row.
#include <algorithm>
#include <array>
#include <cfloat>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <vector>

static_assert(LDBL_MANT_DIG >= 64 && LDBL_MIN_EXP < -10200);
using Real = long double;

struct Point {
    int level;
    int own[3];
};

extern "C" int integrate(int per, int width, int count, int balanced, const Real* values,
                         const int32_t* triples, Real* output, Real* total) {
    if (per<1 || per>16 || width<3 || width>96 || count<1 || count>12288 ||
        balanced<0 || balanced>1) return 1;
    const int users=per*3;
    for (int i=0;i<users*width;i++)
        if (!std::isfinite(values[i]) || values[i]<0 || values[i]>1) return 2;
    for (int j=0;j<count*3;j++)
        if (triples[j]<0 || triples[j]>=width) return 3;
    const int side=per+1, size=side*side*side;
    const int step[3]={side*side,side,1};
    std::vector<Point> lattice;
    for (int a=0;a<=per;a++)
        for (int b=0;b<=per;b++)
            for (int c=0;c<=per;c++)
                lattice.push_back({a+b+c,{a,b,c}});
    std::vector<Real> left(size),right(size);
    left[0]=right[size-1]=1;
    std::fill(output,output+users*width,Real(0));
    *total=0;
    for (int trial=0;trial<count;trial++) {
        const auto* selected=triples+3*trial;
        Real likelihood[48][3];
        for (int i=0;i<users;i++)
            for (int k=0;k<3;k++) likelihood[i][k]=values[i*width+selected[k]];
        if (balanced) {
            for (int j=1;j<size;j++) {
                const Point& cell=lattice[j];
                const auto* row=likelihood[cell.level-1];
                Real value=0;
                for (int k=0;k<3;k++)
                    if (cell.own[k]>0) value += left[j-step[k]]*row[k];
                left[j]=value;
            }
            Real contribution[48][3]={};
            for (int j=size-2;j>=0;j--) {
                const Point& cell=lattice[j];
                const auto* row=likelihood[cell.level];
                Real value=0;
                for (int k=0;k<3;k++) {
                    if (cell.own[k]==per) continue;
                    const Real before=right[j+step[k]]*row[k];
                    value += before;
                    contribution[cell.level][k] += left[j]*before;
                }
                right[j]=value;
            }
            if (std::abs(left[size-1]-right[0])>1e-14L*std::max(left[size-1],right[0])) return 4;
            *total += left[size-1];
            for (int i=0;i<users;i++)
                for (int k=0;k<3;k++) output[i*width+selected[k]] += contribution[i][k];
        } else {
            // With independent allocations each row contributes a sum of three terms.
            Real prefix[49],suffix=1;
            prefix[0]=1;
            for (int i=0;i<users;i++) {
                const auto* row=likelihood[i];
                prefix[i+1]=prefix[i]*(row[0]+row[1]+row[2]);
            }
            *total += prefix[users];
            for (int i=users-1;i>=0;i--) {
                const auto* row=likelihood[i];
                for (int k=0;k<3;k++) output[i*width+selected[k]] += prefix[i]*row[k]*suffix;
                suffix *= row[0]+row[1]+row[2];
            }
        }
    }
    for (int i=0;i<users;i++) {
        Real value=0;
        for (int j=0;j<width;j++) value += output[i*width+j];
        if (std::abs(value-*total)>1e-13L*(*total)) return 5;
    }
    return 0;
}
