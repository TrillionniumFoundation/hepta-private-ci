# Direct 基线新增训练：首次资格结果

冻结提交 [3f806cefed4423ed85dd6a0d817e269ab9482a7e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3f806cefed4423ed85dd6a0d817e269ab9482a7e/experiments/multimodal_output_portfolio/direct_restart_20261225) 的首次资格通过，未重跑、未改变科学源。源码 manifest 为 `b56e64c5ced46f47d1f6bfade008cedb052308fc9f311c454950fe49ebae965f`。完整数值见 [qualification.json](qualification.json)，源、日志、测试 checkpoint 与实际 PNG/token 在原 ZIP 内。

## 修复的比较缺口

既有 direct checkpoint 只保存模型参数，没有保存原 Adam 一阶/二阶矩。因此新增训练必须声明为从既有 240 更新权重出发的 **fresh Adam restart**，不能假称原优化器第 241 步的精确续跑。后续固定两种子各新增 240 更新，使其参数更新次数与 warm Hepta 的 240 预训练加 240 更新可比；训练时间、状态规模及实际费用仍须各自报告。本次资格未加载这两个真实 checkpoint，未开展真实训练或验证。

实现同时保留全部 6 参数组、12 个 Adam 矩、步号、每步历史、来源和环境身份，后续合法分段可精确接续。原 direct 数学公式、剪裁、投影、学习率、效用价格及 fit/validation 分割均保持原协议。

## 首次检查证据

| 检查 | 结果 |
|---|---:|
| 2 种子 × 6 参数组 × 2 步长中心差分 | 24 项，最大 scaled error `2.0622738352099424e-12` |
| 旧 Adam 240 步与新实现 | 6 参数组逐字相同，13 个原历史点相同 |
| 完整 240 与 120 + checkpoint 恢复 + 120 | 全部 18 数组及完整历史逐字相同 |
| 故意重置中间矩 | 最大参数差 `0.40408814260719017`，负对照识别成功 |
| 正负零检查 | 数组位模式与 canonical history 的差异均被识别 |
| 剪裁与投影 | norm `170.37103543773517`，scale `0.029347711523578374`，1 个坐标被投影 |
| 畸形 checkpoint 拒绝 | 8 项全部拒绝 |
| 实际输出载体 | 6 张 PNG 与 6 个 digit token，旧指数矩计算差 `0` |
| 含负对照的合成优化更新 | 841 |
| 真实样本 forward / 真实 checkpoint / 当前确认集 forward | `0 / 0 / 0` |

科学程序用时 `0.5644356459997653` 秒，外层 `0.7730975900012709` 秒；本地 Python 3.12.16、NumPy 2.3.5，affinity 1、BLAS/OMP/MKL 单线程，exit 0。它是实现资格，不能替代稍后在 Colab 的真实数据结果或同主机性能比较。

拒绝项覆盖错误 checkpoint 摘要、错误 profile、步号 241、负二阶矩、错误矩 dtype、非零初始矩、缺失更新历史以及缺少矩数组。首次执行前独审发现的 `+0/-0` 比较缺口已在冻结前修复；当前检查真实比较 dtype、shape 和字节，并比较 canonical 有限 JSON 历史。

## 后续固定执行

下一步依照已发布协议分别从种子 17 和 71 的原 240 更新参数重启 Adam，新增固定 240 更新；仅比较每个种子的原 direct 与新 direct 两个候选，在原 256 validation 上保留全部实际输出、完整联合概率律和费用，不改变既有 All8 选择，不读取当前 517 条确认样本的评分。新增科学结果尚未在此声明。
