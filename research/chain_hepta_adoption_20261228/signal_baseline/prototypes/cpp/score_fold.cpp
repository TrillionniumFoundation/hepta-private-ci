// Standalone numerical reader for one fixed-signal-f64-le-v1 frame.
// Usage: score_fold fold.bin descriptors.f64 prototypes classes scores.f64
#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace {
constexpr std::size_t dim = 234;
using Row = std::array<double, dim>;
using Vec = std::vector<double>;
static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559,
              "IEEE 754 binary64 is required");

void require(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}

std::size_t count(const char* arg) {
    const std::string_view text(arg);
    std::size_t n = 0;
    const auto parsed = std::from_chars(text.begin(), text.end(), n);
    require(parsed.ec == std::errc() && parsed.ptr == text.end() && n > 0, "expected positive count");
    return n;
}

std::size_t bytes(std::ifstream& f) {
    require(f.good(), "open input");
    f.seekg(0, std::ios::end);
    const std::streamoff n = f.tellg();
    require(n > 0 && static_cast<std::uintmax_t>(n) <= std::numeric_limits<std::size_t>::max(),
            "empty or oversized input");
    f.seekg(0);
    return static_cast<std::size_t>(n);
}

void decode(std::ifstream& f, double* out, std::size_t n) {
    std::array<unsigned char, 8192> buf{};
    while (n) {
        const auto batch = std::min(n, buf.size() / 8);
        f.read(reinterpret_cast<char*>(buf.data()), static_cast<std::streamsize>(batch * 8));
        require(f.good(), "read incomplete");
        for (std::size_t i = 0; i < batch; ++i) {
            std::uint64_t bits = 0;
            for (int j = 7; j >= 0; --j) bits = (bits << 8) | buf[8 * i + j];
            std::memcpy(out, &bits, sizeof(bits));
            require(std::isfinite(*out), "non-finite input");
            ++out;
        }
        n -= batch;
    }
}

void encode(std::FILE* f, const Vec& values) {
    for (double v : values) {
        require(std::isfinite(v), "non-finite output");
        std::uint64_t bits = 0;
        std::memcpy(&bits, &v, sizeof(bits));
        std::array<unsigned char, 8> buf{};
        for (auto& b : buf) {
            b = static_cast<unsigned char>(bits & 255u);
            bits >>= 8;
        }
        require(std::fwrite(buf.data(), 1, buf.size(), f) == buf.size(), "write incomplete");
    }
}

// Independent partial sums keep the reduction depth short and reproducible.
double dot(const double* a, const double* b) {
    double lanes[8]{};
    for (std::size_t j = 0; j < dim; ++j) lanes[j % 8] += a[j] * b[j];
    for (std::size_t stride = 4; stride; stride /= 2)
        for (std::size_t j = 0; j < stride; ++j) lanes[j] += lanes[j + stride];
    return lanes[0];
}

void run(const char* model, const char* features, std::size_t k, std::size_t c, const char* path) {
    std::ifstream fold(model, std::ios::binary), inputs(features, std::ios::binary);
    constexpr std::size_t fixed = 18 + 2 * dim;
    const auto m = bytes(fold);
    const auto len = bytes(inputs);
    const auto n = m / 8;
    require(m % 8 == 0 && n >= fixed && c <= n - fixed &&
            k <= (n - fixed - c) / (dim + c) && n == fixed + c + k * (dim + c), "frame length");
    require(len % (8 * dim) == 0, "descriptor shape");
    const auto rows = len / (8 * dim);
    Vec data(n);
    decode(fold, data.data(), n);
    // The first two nine-value arrays belong to the upstream window transform.
    const double* center = data.data() + 18;
    const double* scale = center + dim;
    const double* prototypes = scale + dim;
    const double* weights = prototypes + k * dim;
    const double* bias = weights + k * c;
    for (std::size_t j = 0; j < dim; ++j) require(scale[j] > 0, "descriptor scale");
    Vec norm(k), scores(c), correction(c);
    for (std::size_t i = 0; i < k; ++i) {
        const auto* p = prototypes + i * dim;
        norm[i] = dot(p, p);
    }
    const auto close_file = [](std::FILE* handle) { std::fclose(handle); };
    using Output = std::unique_ptr<std::FILE, decltype(close_file)>;
    Output output(std::fopen(path, "wbx"), close_file);
    require(output != nullptr, "use a new output file");
    Row x{};
    for (std::size_t row = 0; row < rows; ++row) {
        decode(inputs, x.data(), dim);
        for (std::size_t j = 0; j < dim; ++j)
            x[j] = std::clamp((x[j] - center[j]) / scale[j], -4.0, 4.0);
        const auto xx = dot(x.data(), x.data());
        std::fill(scores.begin(), scores.end(), 0.0);
        std::fill(correction.begin(), correction.end(), 0.0);
        for (std::size_t i = 0; i < k; ++i) {
            const double xp = dot(x.data(), prototypes + i * dim);
            const double d = std::max(0.0, xx + norm[i] - 2.0 * xp) / dim;
            const double basis = (std::exp(-d) + std::exp(-4.0 * d)) * 0.5;
            for (std::size_t t = 0; t < c; ++t) {
                const double delta = basis * weights[i * c + t] - correction[t];
                const double next = scores[t] + delta;
                correction[t] = (next - scores[t]) - delta;
                scores[t] = next;
            }
        }
        for (std::size_t t = 0; t < c; ++t) scores[t] += bias[t];
        encode(output.get(), scores);
    }
    require(std::fclose(output.release()) == 0, "close output");
    std::cout << "{\"rows\":" << rows << ",\"classes\":" << c << ",\"prototypes\":" << k << "}\n";
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 6) {
        std::cerr << "usage: score_fold FOLD.bin FEATURES.f64 K C NEW_OUTPUT.f64\n";
        return 2;
    }
    try {
        run(argv[1], argv[2], count(argv[3]), count(argv[4]), argv[5]);
        return 0;
    } catch (const std::exception& ex) {
        std::cerr << ex.what() << '\n';
        return 1;
    }
}
