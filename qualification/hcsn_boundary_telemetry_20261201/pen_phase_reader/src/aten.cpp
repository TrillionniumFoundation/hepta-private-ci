// Fixed equations for the documented phase model. No generic model or script is evaluated.
#include <ATen/ATen.h>
#include <ATen/Parallel.h>
#include <c10/core/InferenceMode.h>
#include <algorithm>
#include <cmath>
#include <cstdint>

using at::Tensor;

// The caller supplies 2,664 validated parameters and 1..512 complete eight-point records.
extern "C" int hepta_forward_aten(const float* values, const std::uint8_t* rows,
                                  std::int64_t n, float* logits, std::int64_t* events) noexcept {
    try {
        if (n <= 0 || n > 512) return 1;
        at::set_num_threads(1);
        c10::InferenceMode guard;
        const auto floats = at::TensorOptions().dtype(at::kFloat);
        auto take = [&](at::IntArrayRef dims) {
            auto v = at::from_blob(const_cast<float*>(values), dims, floats);
            values += v.numel();
            return v;
        };
        const auto mean = take({2});
        const auto sd = take({2});
        const auto table = take({1025,2});
        const auto embed = take({24,2});
        const auto bias = take({24});
        const auto gain = take({2,24});
        const auto head = take({10,48});
        const auto intercept = take({10});
        const auto raw = at::from_blob(const_cast<std::uint8_t*>(rows), {n,8,2}, at::kByte);
        const auto inputs = (raw.to(at::kFloat) - mean) / sd;
        const auto projected = at::linear(inputs, embed, bias);
        if (!projected.isfinite().all().item<bool>()) return 2;
        const auto p = projected.sigmoid() * 1024;
        const auto i = p.to(at::kLong).clamp_max(1023);
        const auto values_at = at::lerp(table.index({i}), table.index({i+1}), (p-i).unsqueeze(-1));
        const auto signal = at::softplus(gain[1]) * values_at.select(-1,1)
                           - at::softplus(gain[0]) * values_at.select(-1,0);
        if (!signal.isfinite().all().item<bool>()) return 2;
        const auto drive = 0.15 + 1.7 * signal.sigmoid();
        auto voltage = at::zeros({n,24}, floats);
        auto filtered = at::zeros_like(voltage);
        auto total = at::zeros_like(voltage);
        Tensor output;
        auto count = at::zeros({n}, at::kLong);
        const double decay = std::exp(-0.2);
        for (const auto& d : drive.unbind(1)) {
            const auto free = d + (voltage-d) * decay;
            const auto hit = free >= 0.5;
            const auto dh = at::where(hit, d, at::ones_like(d));
            const auto vh = at::where(hit, voltage, at::zeros_like(voltage));
            const auto remainder = 0.2 - at::log((dh - vh) / (dh - 0.5));
            voltage = at::where(hit, -dh * at::expm1(-remainder), free);
            filtered = filtered * decay + at::where(hit, at::exp(-remainder), at::zeros_like(filtered));
            const auto phase = (2 * voltage).clamp(0.0,1.0);
            const auto shape = at::exp(4 - 1 / (phase * (1 - phase)).clamp_min(1e-7));
            output = filtered + phase + 0.2 * shape;
            total = total + output;
            count += hit.sum(1);
        }
        const auto result = at::linear(at::cat({total / 8, output},1), head, intercept).contiguous();
        if (!result.isfinite().all().item<bool>()) return 2;
        std::copy_n(result.const_data_ptr<float>(), n*10, logits);
        std::copy_n(count.const_data_ptr<std::int64_t>(), n, events);
        return 0;
    } catch (...) {
        return 3;
    }
}
