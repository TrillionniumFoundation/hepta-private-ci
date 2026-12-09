# 单一 primal v2：实际 Kaggle 资格与原产物读回

本次 source-only 资格已在私有 Kaggle CPU notebook 正式执行并由官方 HeptaRuntime 收集。request 为 `ndu-f5db-common-primal-qualification-v2`，kernel 为 `150800598`、version 为 `1`，原科学子进程退出码为 `0`，官方 router 状态为 `COLLECTED`。没有私有 checkpoint，网络关闭，参数更新数为 0。

源 manifest SHA-256 为 `14509e58e6161fbccfc4f4cfc8b3fd25f2da0f86989fbdd494ff6cc2cd998180`；四个执行文件与七个原 numerical-v5 backend 文件全部保存在 `FROZEN_SOURCE.tar.xz`。它不依赖旧 scratch 路径存在。`ENTRY.py` 是包含该源包的独立执行入口，`PACKAGE.json` 绑定入口、源包、manifest 与 runtime request。任何后续修复均应另建版本，不能改写该封版执行。

## 实际结果

原 `original-output/RESULT.json` 的 SHA-256 为 `53dcaea7b8fb0df57068f230d69d795762ece7d39516a756db6258e27824e832`。实际环境为 Python 3.13.18、Torch 2.11.0+cpu、NumPy 2.1.3，CPU float64，单线程。16 个 case 行全部完成，共持久化 25 个原 primal NPZ。

- 固定 scalar 的 ambient grad 开/关与 gradient required/not-requested 四组合产生完全相同的 primal。
- 六个原 v5 interior 导数逐位相等；真实 width-32、两步 core 的四组合完整状态逐位相等。
- 真实两步 core 的 17 个参数块、8,608 个参数标量与旧 v5 梯度逐位相等；该 fixture 中没有未使用参数。检查覆盖最终输出、完整状态和两步 log-mass。
- `Z=-40` survivor-tail 与 `mu=100` saturated-hit 两个原 law 分叉反例保留正常前向产物，梯度不可用时拒绝整个更新；没有 redraw 或替换样本。
- scalar 参数突变、非有限 loss、最后一步后参数突变、两步间 core mode 突变、未知异常和被篡改的 gradient primal 均按协议处理。

## 证据与独立复核

`RAW_OUTPUT.tar.xz` 是原执行产物归档，SHA-256 为 `c9f575bb8bb51f53cd26c292ad38e2704c759b7def9b839cbe8807559d5ca761`；`CLOUD_EXECUTION.json` 是原子进程包装回执；`hepta-execution-manifest.json` 是官方 notebook 执行 manifest，SHA-256 为 `3f0d4f1df038ea7cc3f50a134540a67f142f8eee283f928a9d1dcad18d942d9d`。`ROUTER_COLLECTED.json` 保留本次官方收集记录。

`INDEPENDENT_READBACK.json` 由独立 NumPy 2.3.5 读回程序生成，不导入科学实现、不重新执行神经模型：核验了官方 manifest 全部 42 个文件、归档全部 28 个产物、25 个 NPZ 的 332 个数组，并对相同 primal 身份的 7 组原数组比较 dtype、shape 与逐字节值。源和产物全部匹配原 manifest。

本版没有归档完整梯度张量。17 块梯度逐位相等的证据是冻结科学程序的实际断言与结果回执，不能改称从原梯度数组独立重算。下一生成器资格将单独保留两侧完整梯度。

这是固定创新、固定小型 core 的数值及更新资格。它没有生成语义媒体，没有训练更新，没有证明全域 totality，也没有证明理想连续或有限机器 law 的梯度无偏性。该版本不会改写旧 numerical-v5 已封模型的统计身份。

## 重现

安装兼容的 Torch 与 NumPy 后，在新的空目录运行本目录的 `ENTRY.py`，可重现同一冻结源码及 fixture。该本地重现会产生新的执行产物，不应覆盖本目录原始云结果。独立字节与数组读回可以使用父目录 `verify_common_primal_readback.py`，指定本目录为 package、指定一个尚不存在的新报告路径。
