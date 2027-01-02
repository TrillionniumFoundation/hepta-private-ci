# Grounded / Programmed 两条研究分支复核（恢复版）

本稿恢复自已保留的原始 GitHub 响应、完整 tools 树及身份比较数据。环境重连清空了 `/tmp`，旧 memo 的最终文本没有单独缓存，因此本稿不是旧文件逐字节恢复。旧文件为 10,027 字节，SHA256 `f26b07a6cfa7987b86b9f5adeb1f537cc75192d992384dd3eb82bd2cd6337ba5`；本稿另有身份。没有重新运行任何旧分支实验。下述“下一步”保持分支审计时的冻结语境，后续 xcalc 接线另行记录。

## 固定范围与内容身份

Grounded 固定在 `e46513b43d3c2f8349eaa4b07b621eb0e1ca469e`，Programmed 固定在 `a0e94a4a833cf4b0b93ec855ccab4b99f5623b06`；比较主线为 `bf1a28e55f85c57cb66e2a0e67466d51baaa8568`。分支是否 diverged 不能判断内容是否已经 cherry-pick。

这次读回并校验了 20 份重点原文，另取 action_live 全部 16 个文件的 Git blob 身份。主线 root tree 为 `63dbb3e6739485d1e544a9f7bc175f8f552617d6`，tools subtree 为 `de35b88234076b14d83ac9925b6d11ccd3a6ba75`：完整返回 5,607 个后代条目、4,996 个 blob，没有截断。20 份已读原文及 action_live 全目录共 27 个不同 blob，在该主线 tools 树内没有同 blob 匹配；三个主要 README/架构同路径读取也返回不存在。这个结论只覆盖该 tools 树，不能排除改写后的等价内容、别名或 research 迁移。

主线 research 大递归读取失败，不能伪称已比完；非递归根返回 236 项。另一个审计线程完成的是较早固定 `1533030` 的 research 树，不能把它当作本次 bf1a28e 的完整树。Grounded 目录接口只返回 1,000 项，达到接口边界，不等于分支完整枚举。见同目录 IDENTITY_CHECK.json。

有一个明确的正向复用结果：Grounded 的 scale_replay.py 锁定的六个共享构建源，在比较主线均逐字节符合其 SHA256：direct_stem 的 __init__.py、upstream/config.py、upstream/model.py、program.py、source_profiles.py，以及 foundation/artifacts.py。具体 Git blob 与 SHA256 见 MAIN_SHARED_SOURCE_CHECK.json。这说明重要构建核心已经在主线，不能因研究包装目录缺少就重造 1B 张量或把该能力归零。

## Grounded：有大张量与真实浏览器行动，但不能把规模当作新增知识

[README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e46513b43d3c2f8349eaa4b07b621eb0e1ca469e/tools/hcsn/grounded_stem_20261230/README.md)、[18 小时检查点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e46513b43d3c2f8349eaa4b07b621eb0e1ca469e/tools/hcsn/grounded_stem_20261230/CHECKPOINT_18H_ZH.md)、[真实行动结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e46513b43d3c2f8349eaa4b07b621eb0e1ca469e/tools/hcsn/grounded_stem_20261230/LIVE_RESULTS_ZH.md) 记录了 100,824,092、503,687,196、996,692,508 个 F32 参数的直接构造，合计约 6.4 GB；进行完整张量写回/读回和前向，没有 GPU 梯度训练。这不是只有一个参数计数宣言，但大块 DCT 等确定性参数也不能自动算成同量独立语义知识。

受保护 cue head 的有限题结果依次为 42/56、41/56、40/56，而三个状态的精确任务控制基线为 56/56；更大参数规模没有呈现相应的该项收益。原记录保留了约 33,000 的头范数与数值风险，不能删掉这些不利结果只报大模型成功。

私有离线 Chromium 中，0.1B 鼠标组与模拟触摸组分别完成 138/138，实际 324 步经过全部 24 层；任务是 23 个已知页面布局乘 6 个新种子。整数直接控制基线也完成 138/138，轨迹相同。它是已存在的真实应用行为证据，强于只有离线单步回放；同时，模拟触摸不是手机系统控制，也不能据此推广到任意网页。该结果没有建立大主干相对强直接控制器的收益。

[organ_resident](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e46513b43d3c2f8349eaa4b07b621eb0e1ca469e/tools/hcsn/grounded_stem_20261230/organ_resident_zh.md) 还记录同一父体上的 9,963 个 F32 编辑、160,000 字节补丁和恢复操作；应按真实局部功能编辑复用，不应把不同子任务的最佳数字拼接成一份已全能的模型。跨域失败仍是范围限制。

## Programmed：七角色与冷恢复真实存在，权限和语言范围仍有限

[架构说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a0e94a4a833cf4b0b93ec855ccab4b99f5623b06/tools/hcsn/programmed_stem_20261230/ARCHITECTURES_ZH.md)、[README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a0e94a4a833cf4b0b93ec855ccab4b99f5623b06/tools/hcsn/programmed_stem_20261230/README.md)、[24 小时复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a0e94a4a833cf4b0b93ec855ccab4b99f5623b06/tools/hcsn/programmed_stem_20261230/REVIEW_24H_ZH.md) 包含 Perception、Memory、Prediction、Control、Action、Verification、Learning 七角色的 CellHead/RoleKernel 与实际 owner 提交；每个组合的记录为 3,640 次。各角色的有限数值读出不等于七家族所有业务能力；记录中的公共输出/预测错误 74 仍存在，不能把所有 gate pass 写作预测无误。

[joint_language_owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a0e94a4a833cf4b0b93ec855ccab4b99f5623b06/tools/hcsn/programmed_stem_20261230/joint_language_owner/README_ZH.md) 与 [joint_role](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a0e94a4a833cf4b0b93ec855ccab4b99f5623b06/tools/hcsn/programmed_stem_20261230/joint_role/README_ZH.md) 提供 12 次本地部署变化、11 次归档、14 次冷续行。它们针对已知文本位置及预排序候选，KN8 适配器本身已经提供结构信息，不能把该次序优势计为底层核学习到的预测增益。两套本地历史同步回滚时仍可各接受旧请求一次；DENY_ALL 范围没有授予外部行动能力。

## action_live：应复用的真实应用适配层

[action_live README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a0e94a4a833cf4b0b93ec855ccab4b99f5623b06/tools/hcsn/programmed_stem_20261230/action_live/README_ZH.md) 与 [RESULTS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a0e94a4a833cf4b0b93ec855ccab4b99f5623b06/tools/hcsn/programmed_stem_20261230/action_live/RESULTS.json) 是这次分支复核中最值得直接接线的局部成果。

它在独立 Xvfb 内运行已安装的 X.Org xcalc 1.1.2 TI 模式，实际使用 XTest 鼠标按下/释放；读取 XGetImage 的 LCD 像素，以预先校准的十个数字和负号码本识别，再与同一个临时应用的 PRIMARY 选区文本交叉检查。控件身份与几何来自真实 X 窗口树和固定 XCalc 资源，不是通用 OCR 或跨应用语义感知。两个窗口尺寸分别为 226×394 与 300×500；首次校准的码本用于后一新进程。

主实验 HIA 与直接规则分别 20/20，八项条件分支分别 8/8，负例误接收分别 0/8；每一策略共 360 次左击、180 次双重读回，HIA 696 次调用。flat 为 14/20，no_lcd 为 4/8，zero 为 0/20。故障实验各 12 条，HIA 与直接规则均为 7 正确、3 错误、2 中止。这些实际失败显示：可见数字不一定识别隐藏的错误操作符，指针到位也不能保证应用事件有效。

HIA 路径是有限词类权重与仓内 Q24 原生插值算子组合；四类词权对角 11、非对角 −4、阈值 10、间距 7。文本解析、步骤组合和部分执行恢复在宿主。直接规则是有力对照，并没有证据表明 HIA 在这批样例优于它；也没有完成大型 foundation 的全模态头。

下一步应复用它的独立显示隔离、真实窗口绑定、限定坐标动作和像素/选区观察，把本轮已经冻结的 object_tasks Session 与 NativeIntegerCell 接到该真实应用。应保留原 Cell/Session owner、回执和时间边界，而不是整体合并旧分支、沿用旧解析器冒充新语义，或再构造一套大张量只为增加参数数目。新增接线必须独立声明正常、漏按、持续失效、歧义/过期、直接控制对照与实际成本；未运行之前不能写为完成。

## 对干细胞选择的影响

这次复核不支持把整个系统统一压成 16 状态 Pair，也不支持宣称一个架构已获全局最优。可审核建议是：保留任务所需的双状态/连续状态主干、非衰减事实与程序、原 owner 与角色头；在明确相关观测律的局部问题使用 Pair 联合算子。需要完整 counts、age、reset 的任务继续保留这些充分状态，不以相位概率代替全部 NDU 状态。

旧分支已经证明的直接构造、真实浏览器/计算器行为和局部部署进度应计入总进度；本轮实际新增应按可逐文件比较的小模块与边界修复计量。孤立的最好结果不能组成一个已经完成全模态、手机控制、自我编辑 RSI 的基座。
