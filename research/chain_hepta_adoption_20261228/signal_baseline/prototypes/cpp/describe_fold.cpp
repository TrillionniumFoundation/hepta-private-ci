// Convert raw 125-by-9 FP32 windows to the 234 FP64 inputs of score_fold.
// Each input/output file is little-endian, row-major and headerless.
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <type_traits>

namespace {
constexpr std::size_t samples = 125;
constexpr std::size_t axes = 9;
constexpr std::size_t channels = 12;
constexpr std::size_t features = 234;
constexpr double floor_value = 0.0001;
using Window = std::array<float, samples * axes>;
using AxisStats = std::array<double, 2 * axes>;
using Series = std::array<double, samples>;
using Features = std::array<double, features>;
using Complex = std::complex<double>;
static_assert(sizeof(float) == 4 && sizeof(double) == 8 &&
              std::numeric_limits<float>::is_iec559 && std::numeric_limits<double>::is_iec559,
              "IEEE 754 binary32 and binary64 required");

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

template <class Real, std::size_t N>
void read_row(std::istream& file, std::array<Real, N>& row) {
    std::array<unsigned char, N * sizeof(Real)> bytes{};
    file.read(reinterpret_cast<char*>(bytes.data()), bytes.size());
    require(file.good(), "incomplete row");
    std::size_t pos = 0;
    for (auto& value : row) {
        using Word = std::conditional_t<sizeof(Real) == 4, std::uint32_t, std::uint64_t>;
        Word bits = 0;
        for (std::size_t j = 0; j < sizeof(Real); ++j)
            bits |= static_cast<Word>(bytes[pos++]) << (8 * j);
        std::memcpy(&value, &bits, sizeof(value));
        require(std::isfinite(value), "non-finite input");
    }
}

struct Close {
    void operator()(std::FILE* file) const { std::fclose(file); }
};
using File = std::unique_ptr<std::FILE, Close>;

template <class Real, std::size_t N>
void write_row(std::FILE* file, const std::array<Real, N>& row) {
    std::array<unsigned char, N * sizeof(Real)> bytes{};
    std::size_t pos = 0;
    for (const auto value : row) {
        require(std::isfinite(value), "non-finite output");
        using Word = std::conditional_t<sizeof(Real) == 4, std::uint32_t, std::uint64_t>;
        Word bits = 0;
        std::memcpy(&bits, &value, sizeof(value));
        for (std::size_t j = 0; j < sizeof(Real); ++j)
            bytes[pos++] = static_cast<unsigned char>((bits >> (8 * j)) & 255);
    }
    require(std::fwrite(bytes.data(), 1, bytes.size(), file) == bytes.size(), "incomplete write");
}

// Decimate times by residue modulo 5 at each of three stages.
// All subtransforms use a single table of roots of unity.
class Spectrum {
    std::array<Complex, samples> roots{};

    template <std::size_t N>
    void transform(const double* data, Complex* out) const {
        if constexpr (N == 1) {
            out[0] = data[0];
        } else {
            static_assert(N % 5 == 0 && samples % N == 0);
            constexpr auto n = N / 5;
            constexpr auto stride = samples / N;
            std::array<Complex, N> terms;
            for (std::size_t r = 0; r < 5; ++r)
                transform<n>(data + r * stride, terms.data() + r * n);
            for (std::size_t k = 0; k < N; ++k) {
                auto sum = terms[k % n];
                for (std::size_t r = 1; r < 5; ++r)
                    sum += roots[stride * ((k * r) % N)] * terms[r * n + k % n];
                out[k] = sum;
            }
        }
    }

public:
    Spectrum() {
        roots[0] = 1.0;
        const long double angle = -2.0L * std::acos(-1.0L) / samples;
        for (std::size_t k = 1; k <= samples / 2; ++k) {
            const long double phase = k * angle;
            roots[k] = {static_cast<double>(std::cos(phase)), static_cast<double>(std::sin(phase))};
            roots[samples - k] = std::conj(roots[k]);
        }
    }

    void bands(const Series& centered, std::size_t channel, Features& result) const {
        std::array<Complex, samples> frequency;
        transform<samples>(centered.data(), frequency.data());
        constexpr std::array<std::size_t, 7> edges{1, 2, 4, 8, 16, 32, 63};
        for (std::size_t band = 0; band + 1 < edges.size(); ++band) {
            double energy = 0.0;
            for (std::size_t k = edges[band]; k < edges[band + 1]; ++k)
                energy += std::norm(frequency[k]);
            result[(3 + band) * channels + channel] =
                std::log(std::sqrt(2.0 * energy) / samples + floor_value);
        }
    }
};

void normalize(Window& signal, const AxisStats& stats) {
    for (std::size_t i = 0; i < signal.size(); ++i) {
        const std::size_t axis = i % axes;
        const double z = (static_cast<double>(signal[i]) - stats[axis]) / stats[axis + axes];
        signal[i] = static_cast<float>(std::clamp(z, -5.0, 5.0) / 5.0);
    }
}

Features describe(const Window& signal, const Spectrum& spectrum) {
    std::array<Series, channels> x;
    for (std::size_t t = 0; t < samples; ++t) {
        for (std::size_t j = 0; j < axes; ++j) x[j][t] = signal[t * axes + j];
        for (std::size_t g = 0; g < 3; ++g) {
            double squared = 0.0;
            for (std::size_t j = 3 * g; j < 3 * (g + 1); ++j) squared += x[j][t] * x[j][t];
            x[axes + g][t] = std::sqrt(squared);
        }
    }
    Features result{};
    for (std::size_t j = 0; j < channels; ++j) {
        auto& y = x[j];
        double sum = 0.0;
        double diff_power = 0.0;
        for (std::size_t t = 0; t < samples; ++t) {
            sum += y[t];
            if (t > 0) {
                const double diff = y[t] - y[t - 1];
                diff_power += diff * diff;
            }
        }
        const double mean = sum / samples;
        double variance_sum = 0.0;
        for (double& value : y) {
            value -= mean;
            variance_sum += value * value;
        }
        const double rms = std::sqrt(variance_sum / samples);
        result[j] = mean;
        result[channels + j] = std::log(rms + floor_value);
        result[2 * channels + j] = std::log(std::sqrt(diff_power / (samples - 1)) + floor_value);
        spectrum.bands(y, j, result);
        for (double& value : y) value /= std::max(rms, floor_value);
        constexpr std::array<std::size_t, 5> lags{1, 4, 8, 16, 32};
        for (std::size_t h = 0; h < lags.size(); ++h) {
            const std::size_t lag = lags[h];
            double cross = 0.0;
            for (std::size_t t = lag; t < samples; ++t) cross += y[t] * y[t - lag];
            result[(9 + h) * channels + j] = cross / (samples - lag);
        }
    }
    static_assert(features == 14 * channels + channels * (channels - 1) / 2);
    std::size_t index = 14 * channels;
    for (std::size_t i = 0; i < channels; ++i) {
        for (std::size_t j = i + 1; j < channels; ++j) {
            double cross = 0.0;
            for (std::size_t t = 0; t < samples; ++t) cross += x[i][t] * x[j][t];
            result[index++] = cross / samples;
        }
    }
    return result;
}

void run(const char* fold, const char* raw, const char* out, const char* normalized) {
    std::ifstream model(fold, std::ios::binary), windows(raw, std::ios::binary | std::ios::ate);
    require(model.good() && windows.good(), "open inputs");
    AxisStats stats;
    read_row(model, stats);
    for (std::size_t i = axes; i < stats.size(); ++i) require(stats[i] > 0, "axis scale");
    constexpr std::streamoff row_size = axes * samples * sizeof(float);
    const std::streamoff bytes = windows.tellg();
    require(bytes > 0 && bytes % row_size == 0, "raw window size");
    const auto rows = bytes / row_size;
    windows.seekg(0);
    File output(std::fopen(out, "wbx"));
    require(output != nullptr, "use a new feature file");
    File optional;
    if (normalized) {
        optional.reset(std::fopen(normalized, "wbx"));
        require(optional != nullptr, "use a new normalized file");
    }
    const Spectrum spectrum;
    Window signal;
    for (std::streamoff row = 0; row < rows; ++row) {
        read_row(windows, signal);
        normalize(signal, stats);
        if (optional) write_row(optional.get(), signal);
        write_row(output.get(), describe(signal, spectrum));
    }
    if (optional) require(std::fclose(optional.release()) == 0, "close normalized output");
    require(std::fclose(output.release()) == 0, "close feature output");
    std::cout << "{\"rows\":" << rows << ",\"features\":" << features << "}\n";
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 4 && argc != 5) {
        std::cerr << "usage: describe_fold FOLD.bin WINDOWS.f32 NEW_FEATURES.f64 [NEW_NORMALIZED.f32]\n";
        return 2;
    }
    try {
        run(argv[1], argv[2], argv[3], argc == 5 ? argv[4] : nullptr);
        return 0;
    } catch (const std::exception& ex) {
        std::cerr << ex.what() << '\n';
        return 1;
    }
}
