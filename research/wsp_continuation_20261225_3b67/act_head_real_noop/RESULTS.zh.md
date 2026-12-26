# 真实 ACT head NOOP：72 行逐字通过

本次复用原 child 的 72 条 `[1,256]` F32 激活、原 A/B 和基座 ACT2 W/b，执行原 `MaskedActionLinear`。72 行各 8 字节全部等于原 full-forward 缓存，参数前后原字相同。完成 72 次 head、72 次基座分支 hook、72 次原 v2 推理；完整 encoder、梯度、优化器、权重编辑、broker 调用均为 0。

H job `1a2ae35ef1a-d253-2838f` 明确 succeeded / exit 0。原 RESULT 159,131 B / `7ae7e1cb247539b166968c35ba770d07ffb75ceaa86234dd8e40154dfaf56d1b`；科学源始终 18,825 B / `23344365ad72ae8cd8a74f35282069754200b9a87279e18c548b6d6881f945c3`。没有为匹配输出改容差或后端。

256 维基座层读取全部输入，原 rank-one 分支读取前 64 维，A 为 `[1,64]`、B 为 `[2,1]`。本次没有再执行完整 Laya。旧 parent/child 的 144 次 full forward 保留原实验身份。

## 已曝光 ACT40 的既有行为

索引 32–71 为 40 条已曝光 ACT 行：parent-correct=true 对应 ACT=0，false 对应 ESCALATE=1，各 20 条。其余 PRICE32 只作保持区，没有当作 ACT 标签。

| 项目 | 结果 |
| --- | ---: |
| Raw argmax | 40/40 ACT=0 |
| Raw 正确数 | 20/40 |
| v2 ACT 概率 | 0.7186639957832804–0.7327996260681237 |
| v2 推荐 | 40/40 ESCALATE_RESEARCH_ONLY |
| 覆盖 / abstain | 40 / 0 |
| Brier / NLL | 0.3018084734660983 / 0.8092686059703672 |
| Raw / v2 诊断成本 | 1.5 / 0.5 |

成本沿用 wrong=3、escalate=0.5。v2 的 0.5 来自统一升级规则，不是学得的标签区分，更不是本轮编辑、交易或 NDU 收益。

冻结 T=2688.9150390625 确实用于 v2 概率导出。`training_only_temperature` 指 T 的选取只使用训练数据，不是推理不用 T。所有概率低于原 5/6 推荐阈值。正温度不改变 raw argmax；原 v2 ACT 门的理想间隔却是 z0−z1≥T ln5，并须满足原 OOD 与实际 F64 实现。Raw 翻转不自动构成推荐改善。没有修改温度、阈值、profile、交易权限或标签，也没有新泛化声明。

## 原字与基座读取

原 adapter 为 9,988 B / `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。A 的 SHA 为 `cd44e16092a00abfefd88451f0ac33492eeb9b7135c6ffe549833c9726878999`，B 为 `21f3e60d588f19467fdade8d513fff9ceb9403d1837c3cf919c3d3959b0dbc4f`。

基座仅读 8 B 头长度、17,504 B header 和两张量 1,028 B F16 payload，共 18,540 B；核张量 SHA 后扩展为 F32。没有再全哈、下载、复制或实例化 643.8 MB 基座。该点状资格不能扩成所有 encoder 输入的等价证明。

## 环境失败与精确恢复

v1 旧 Torch 目录缺少主源和共享库，仅形成 namespace，失败于 `torch.__version__`；当时 head、标签、梯度等调用均为 0。环境 v2 下载在 240 s 上限内未完成，前缀与失败原件保留。v3 精确 HTTP206 Range 续齐 209,533,799 B 原 wheel，核 SHA `f089c94912c955269a20e5fee6b6a371209b610849c9ece26e908a748d87a723` 后，安装器误将 setuptools 的 16 个正常 vendored metadata 计作主 metadata，因而明确失败，尚未导入模块或运行科学。

全部 8 个缓存 wheel 的原 SHA、路径、顶层 metadata 与版本随后只读核过。v4 只修正唯一顶层 metadata 条件，复用已核 Torch 安装，使用七个小依赖 cache，仅下载原锁余下两项。未升级包、改系统/旧路径或重下基座。科学 v2/v3 从未派发。

最终环境 RESULT 22,897 B / `9bf3e351c14c4297e2bf7b3e542c0cebcbb75574ab7b74c20ddb2406c70c94ea` passed / exit0。Python 精确字符串、Torch2.15.0+cpu、NumPy2.3.5、AVX512、2/1线程、IEEE 等均与原 profile 相同。外层实际启动门绑定 RESULT 原字、成功终态、恢复 source/protocol、十包身份和 Torch alias，再核 15,458 个文件共 794,008,293 B，门通过后才 exec 原 NOOP。没有只信任协议的 required_status 文本。

## 成本和边界

科学核心总 wall/CPU 为 1.6512801370117813 / 1.4839108980000002 s；写结果前为 1.650639807106927 / 1.483624933 s，RSS 274,800 KiB。外层验证另计 wall/CPU 2.386488672113046 / 0.6983323010000001 s，不把相加值冒称直接测量的整个 job 时长。

环境 v4 wall/CPU 为 27.510766878025606 / 2.624937981 s，RSS259,976 KiB。失败环境 v2/v3 分别消耗 wall 240.01264090905897 / 62.08075832715258 s，均保留成本。单次时间不支持普遍加速结论。科学资源请求仍是 CPU200%、2GiB、135s、nice19；没有扩大原预算。

实际 glibc2.43；libm 为1,198,376 B / `9f9e1940647ef9b9fca3c1f683ca26757244faf8010232493d45b4cecbad3a08`。这里只闭合身份，没有证明 pow 的全域相对误差，也没有证明所有候选的底层算序。逐候选精确 S≤L²D 可与原 F64 gate 取交集，不能替代原规则后宣称覆盖整个原机器族。

## 归档和下一步

七个 F32LE 原字数组已完整回收：72×256 激活、72×2 base/replay logits、2×256 W、2个bias、64个A、2个B。私有 ZIP 为87,670 B / `8c0ecc82aa360dd95eb4d7e1f1081ee99e7adc0d58ad5be2d40ba490d9783220`，20成员全部核对。远端原输出子目录仍名 results_v3，位于当前 act_head_noop_v4 下；本地收在 results/，只是收集路径变化，原字不变。

后续先冻结固定 B、完整64维 A 家族的几何与有限精度资格，分别报告原父参考/原预算和当前 child 参考/增量预算；PRICE 理想零空间与实际逐字保持分开。对 raw、原 v2 阈值和 OOD 分别判断，保持 T 和阈值。只有留下真实可修复空间才冻结同支持、同族、同预算的直改/BP；当前没有权重候选或提前 BP。


