# fresh128 全根保护：854 行隐藏表示选择器

唯一保存证据执行已经完成。17 个缺口世界沿用价值计算前冻结的 SQ 策略，其余 111 个世界保护原 BP4；每个原 law 分别取正概率根闭包，再按 world/state 合并。最终只需 **854 行**：SQ 136 行、其他 BP4 718 行。加上直接复用的旧 design161 π* 1,387 行，后续保护域为 **2,241 个状态**。本次没有提取 H，也没有求共享 Q147 权重。

| 操作 | 实际数量 |
| --- | ---: |
| 原世界 / 完整状态解码 | 128 / 56,392 |
| tar 内内容 SHA 校验 | 640 |
| 新 BP4 分 law 根支持遍历 | 222 |
| 支持状态访问 / 边访问 | 1,436 / 1,214 |
| 原 SQ 闭包直接复用 | 17 份 / 136 行 |
| 111 世界 BP4 并集 | 718 行 |
| 原根精确分数与 floor 检查 | 256 |
| 完整既有目标策略材料化 | 128 份 / 56,392 个 uint8 word |
| 新 Actor、head、H、value DP、Boolean viability、optimizer、backward、HIA native、entropy、world、weight edit | 全部 0 |

两种 law 的根支持集合在全部 128 世界上相同；本次对其他 111 世界只沿选中 BP4 动作遍历，不宣称重新核验其所有动作的后继支持或概率相同。原 Actor 的 first-argmax 资格由完整源文件 SHA 继承，没有再次计算 56,392 行的保存 head 分数或整数 dot。

总 CPU 3.790794196 秒、wall 4.724419640002452 秒，RSS 98,816 KiB。原 hard CPU 30 秒、wall 60 秒、AS 512 MiB 保持不变。只读解码使用明确独立的本地 Python 3.12.16 stdlib 平台；这不是原 Actor 数值平台迁移。

在目标策略的完整根闭包上逐状态实现相同动作，才能由相同动作和转移归纳得到相同路径分布与根价值。这将让 17 个 SQ 根继承包络保证、111 根保持 BP4、旧161继承 π*。共享输入别名、线性可分、F32 舍入和实际 Actor 门仍待验证。SQ 模式事先指定，S 保留抽象对照，不根据新价值换模式。

## 固定身份与原件

- 协议：`61b4db819a57f784f86fb458b97f899fb762394a4cc3d56f0512ae9ec2e373a9`
- RESULT（1494 B）：`508aa72a4a48dc2fc8182f2ca70d88a5ac70ca545ce2c60115473f14a9d3f7f4`
- SELECTOR_FROZEN（206669 B）：`9f628be4be25ebc2f578f7935942639d131e6b91c16077fc05b6c35921b8ad82`
- 拼接完整目标策略 uint8 SHA：`0ba5eb4ad28d8853fe33d33fd04b4aeea48e55b940fe2f9c796a63b471746cce`
- 执行回执：`de44ab2ed03cde3cf7b9a1e545bb1d063806e694696955a75e38e08e5f648615`

260 个原输出内容 pins 已全验。Git 交付直接提供完整源码、协议及关键结果；`ALL_ORIGINAL_OUTPUTS.private.zip` 包含整个原 run 目录，包括所有完整策略、逐世界进度及清单。Library 的完整 281 成员包为 251289 B，SHA `9916eae185dbbc20c1f26e00a0ce44e99e2acec32c844e22a7833d5213016643`。

ROOT 审阅文件曾在 ENOSPC 时留下零字节原件；这没有触发运行。空间恢复并检查超过 16 MiB 后，才以同一协议唯一启动并 exit 0。之后工作区短暂离线，原科学结果已经保全，没有重新运行选择器。

下一封套仅准备 854 次原 BP4 Actor 的被动 tanh 捕获，原 Python/NumPy/BLAS/FE_TONEAREST 与 affinity 0–47 保持不变；q、belief、logit、mass、bank 和动作逐位对账。旧 1,387 行直接复用。当前没有新 checkpoint 或泛化结论，历史 direct planning=false 保持不变。
