# 单一 primal v1：原执行与完整读回

request `ndu-f5db-common-primal-qualification-v1` 于 2026-12-09 在私有 Kaggle CPU notebook `150798168`、version `1` 完成首轮实际资格。原科学子进程退出码为 0；没有优化器更新，没有私有 checkpoint。

原结果保留于 `original-output/RESULT.json`，SHA-256 为 `ce250ffcf589db6025dd1785f0125b83ed5aa581ac5fe4c9afb5f13199725f62`；全部 19 个 primal NPZ 以及 stdout/stderr 均在同目录。原归档 `RAW_OUTPUT.tar.xz` 的 SHA-256 为 `aed71e3b18505cf31691039abf161afc4617a0266189c970eaa878a056e2826b`。官方执行 manifest 的 SHA-256 为 `3799afc772321c46c046f10c5f4400cd68c30cb57aef8d6918e976cf47ef5efd`。

首次 router collection 在 180 秒观察限内超时，第二次原 identity collection 返回 `DOWNLOAD_TRANSPORT_ERROR`。第三次只读 collection 的原平台启动为 `launch_unknown`，之后查询该 job 目录不存在、同幂等 key 未重启；这些原回执完整留在 `TRANSPORT_HISTORY.json`。科学 kernel 始终使用原 identity，没有重跑或更换样本。

随后通过官方 `hepta-kaggle-account qiqian batch artifacts` 对同一个 provider request `hc-a9b49d5f2788ee2e58f33d1d68b7f27845e6f677` 读取原 version 的产物，采用 90 秒 HTTP timeout 和较长本地观察限。官方 adapter 完整验证源身份、manifest、大小和 SHA，并返回全部 37 个文件（含 manifest）。router 之后复用该已验证缓存，最终状态为 `COLLECTED`，missing expected artifacts 为空。

`INDEPENDENT_READBACK.json` 使用独立 NumPy 读取，核对官方 manifest 的 36 个成员、原归档全部 22 个文件、19 个 NPZ 的 244 个数组及 7 组相同 primal 的 dtype/shape/逐字节相等；不导入科学实现，不重新运行神经模型。执行源、独立 source-only tar、manifest、平台回执、全部原结果均在本目录。

v1 覆盖 scalar 四 grad 组合、六坐标 v5 导数、两个数值 law 分叉反例、实际两步 width-32 core 状态 parity、整路径更新拒绝以及未知异常/错误 primal 注入。增强的全 core 梯度与最终参数冻结资格单独封为邻接 `law-profile-v2`，没有覆盖 v1 原源码或产物。本版不归档全梯度张量，不证明全域 totality、总体梯度无偏、真实媒体或训练改善。
