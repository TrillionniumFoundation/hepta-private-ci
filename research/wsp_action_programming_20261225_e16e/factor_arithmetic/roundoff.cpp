#include <cfenv>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <limits>
#include <vector>

static float mul(float a, float b) { volatile float c = a * b; return c; }
static float add(float a, float b) { volatile float c = a + b; return c; }

static float dot(const std::vector<float>& a, const std::vector<float>& b) {
    float result = 0.0f;
    for (std::size_t i = 0; i < a.size(); ++i) result = add(result, mul(a[i], b[i]));
    return result;
}

int main() {
    static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559, "IEEE binary32 required");
    if (std::fesetround(FE_TONEAREST) || std::fegetround() != FE_TONEAREST) return 2;
    std::vector<float> x(768, 0.0f), a(768, 0.0f), a3(768, 0.0f);
    x[0] = 1.0f; x[1] = std::ldexp(1.0f, -24); x[2] = -1.0f;
    std::cout << std::setprecision(17) << "[";
    bool first = true;
    for (int exponent : {0, 10, 20, 40, 60, 100}) {
        for (int i = 0; i < 3; ++i) {
            a[i] = std::ldexp(1.0f, exponent);
            a3[i] = mul(3.0f, a[i]);
        }
        float inner_a = dot(a, x), inner_a3 = dot(a3, x);
        float output = add(mul(1.0f, inner_a3), mul(-3.0f, inner_a));
        std::uint32_t word = 0;
        std::memcpy(&word, &output, sizeof(word));
        if (!std::isfinite(output)) return 3;
        if (!first) std::cout << ",";
        first = false;
        std::cout << "{\"exponent\":" << exponent << ",\"inner_a\":" << inner_a
                  << ",\"inner_a3\":" << inner_a3 << ",\"output\":" << output
                  << ",\"output_word\":" << word << "}";
    }
    std::cout << "]\n";
    return 0;
}
