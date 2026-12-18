# 新 8 内容独立 v2 编码实际证据

原科学源冻结 7581f7a786372f26543de45f2ebab39d6fad2f9b；原请求冻结 f2b9eca5cdeb03aaed8cd54b03ff2a2ff5ee4444。v2 唯一实际 job 1a28934845c-774e-5559 succeeded，exit 0，完整持久 stdout 805 B / stderr 230 B（原 torch.jit.load FutureWarning）。

实际进入并完成一批 8 图 CLIP 编码和一批 8 图 MUNI 编码；CLIP dense MAC 648102150144，encoder Linear MAC 239075328。CPU 64.787410495 秒、墙时 70.88750275224447 秒、peak RSS 1943900160 B。实际 cgroup 4 GiB、CPU 100%、nice 15、原 CPU float32 venv 均有原回执。无 generator、无新噪声抽样、无质量、无策略拟合、无训练。

ORIGINAL_ENCODER_RESULTS.zip 是单一 canonical 原包，2,344,488 B，SHA256 e67c4bb88fbfac3ea839a34be7ad9881a09cc10a45d944ee33d0bdb6719783ec，Git blob 9f00dff5fbe3cc0763af116ca599d05b29df3a0f。包含 30 个未改成员：全部 20 个 result/manifest 文件、7 个原科学源、实际 launcher/runtime/source binding。远端封装与本地只读核验均逐成员 CRC/size/SHA256 相等；本地还核对全部 7 个科学 Git blob 和 encoding-only RESULT。验证没有解读数组或计算任何质量。

36 个固定版本、连续字节区间均保留原生返回，单 SSH 读取。恢复上下文时未找到后续 chunk 的已提交记录，因此从最后已持久 chunk 后继续；不据此推断被截断调用是否曾返回，无科学重放。

原 v1 job 1a2892a84c2-774e-54e1 已正式 future-fenced，但历史执行和费用仍 unknown，未并入 v2 精确费用、未置零、未退款，当前历史进程 quiescence 未被证明。完整原 fence 另存 encoder_original_v1。v2 本身 encoding-only，后续新8生成/决策/评分是单独证据链。
