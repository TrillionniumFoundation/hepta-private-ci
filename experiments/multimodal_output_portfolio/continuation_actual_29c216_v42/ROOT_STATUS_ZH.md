# NDU 多模态输出组合：真实基线、反向执行诊断与新推导

## 当前结论

固定两行开发输入的完整同点计算已经实际成功，获得全局 NDU 及四项质量 CE、共享 encoder 权重的十份反向票据。基线数值为 J=0.7457633977100735，H_T=0.7096738399591629，H_I=0.9890221683730207，H_A=0.9993941150590212，H_V=0.9801635138593441。这些是已曝光开发输入的基线，尚未获得新权重候选的完整端点提升。

当前实现中的主要数学问题已具体定位：硬终端在严格不跨离散边界的局部区域内恒定，直接生成参数的 held 终端路径因而为零；共享 encoder W 仍可通过初值、控制概率、事件律和状态偏好产生梯度。新增离散输出律使用风险倾斜概率梯度，并沿实际递归 CE/C0 图传递祖先伴随。其六组固定有理检验已实际通过，完整生成 outer 正在实现。

## 本次实际完成的计算

| 项目 | 实际结果 | 原始证据 |
|---|---|---|
| 完整同点 | job `1a2bd0a8d65-49c7-97b0`，exit 0，完整持久 stdout/stderr；2 行、16 children、256 ticks、18 bundles/72 payload、47 CE cells/94 raw CE | `point_actual/COMPLETE_LOCAL_ORIGINALS.zip`，含完整 1,544,440 B RESULT 与原 normal |
| 数值算子与票据 | 8 LINEARIZE、8 VJP；10 个 row/column cotangent，未更新参数 | 同点完整 RESULT、receipt、process 及根读回报告 |
| 基线原档独立字节读回 | 原 99,597,944 B ZIP；第一次完成 14,637 成员后按预设 150 秒上限失败，续读完成余下 2,138；合计 16,775 | `replay_actual/COMPLETE_LOCAL_ORIGINALS.zip` 中两次独立 normal；第一次仍记失败，非单次原子快照 |
| 十 R 元数据 | job `1a2bd340445-49c7-9ded` 成功；核同 30,720 个 F64 seed words、37 个选中图及原始关联，无新梯度计算 | `ten_replay_metadata/COMPLETE_LOCAL_ORIGINALS.zip`、完整原 TEN_REPLAY_PLAN |
| 首两路 J-R | `1a2bd421a43-49c7-9fdc` 与 `1a2bd423ea4-49c7-9fe4` 均真实失败；仅完成 2 个 capture，尚未调用 projection/VJP | `replay_actual/COMPLETE_LOCAL_ORIGINALS.zip` 中实际失败 stdout、status、RESULT、完整 manifest |
| 六组边界检验 | 原 `1fed054…` 源，实际 exit 0；6 request、6 return、28 checks；27 成员完整原 ZIP 已独立 SHA/CRC/EOF 核同 | `hard_terminal/actual/ORIGINALS.zip`、receipt、RESULT 与本地执行原件 |

共享权重来自 `language_model.embedding_projection.weight`，形状 768×512，1,572,864 B，SHA256 `3b564a94559705ba73e4e11808e0d4658b21283893f169d9994446e1849d470b`。同点 RESULT SHA256 为 `db0dd625833a5d9cd8f781a2875e8a817a606679c6eb80d409ed299fb6a77be3`。

## 回放失败的实际原因与修复方向

两路 J 在 `desktop_environment.current_record` 的当前环境清单比较处失败，发生在投影调用之前。独立只读作业 `1a2bd478363-49c7-a090` 随后完整读取环境，发现准确 13 项差异：12 个 `wheelhouse/*.whl` 安装缓存已被删除，另有 `wheelhouse` 目录的 mtime/ctime 变化。删除共 281,284,949 B；其余 23,134 个条目（包括已安装运行环境的内容及元数据）与历史准备原字一致。观察不能归因是谁执行了删除。

原清单为 23,147 条/1,365,155,505 B；当前为 23,135 条/1,083,870,556 B。当前完整清单 7,171,974 B，SHA256 `ba5206a32d4eecf458f472ffd4df06a7564a9b4feaf16e3ebfc8539c02446c97`；完整差异 6,422 B，SHA256 `fd31785bc7e6d1c1a73eaf4d4306d0c38bc15043174e12087297c29c0787577e`。

下一执行版本将明确区分历史 F 来源与新 R 来源，绑定这个实际缓存删除转移和当前完整清单，继续逐项核验已安装依赖。其实现尚在进行；旧两次失败保留，其他八路科学回放暂未启动。原十份余切票据、两次实际 F 和成功同点均可按各自原来源保留，不能把尚未完成的新 R 写成成功。

## 新推导与代码

`hard_terminal/` 保存完整新源、证明与协议。归一负指数 CE 的局部 logit bar 为 `(p-w)/eta`，递归目标还需要祖先实际 CE/C0 伴随；普通线性回报的 likelihood-ratio 不能替代该风险目标。固定六组关系覆盖零 held 梯度但存在有限提升、正 held 梯度与相反有限结果、风险倾斜、同信息 alias、NDU 与可选质量下限的取舍，以及共享梯度抵消。

新文本输出律库在读目标前冻结两个 ASCII 结果，通过原 compose/codec/visible-check/硬评分接口取实际回报，只允许修改首 missing 文本槽的 94 个 bias 参数。相同 exact hard Fraction 用恒等式保留共同值与精确零概率梯度；不以 clipping 掩盖数值越盒。六组检验仅验证这些固定代数关系；完整两端点、每端点 36 bundles/144 payload 的生成实验尚未执行。

`hia/` 的两份完整包保留历史 R7 的已完成原件与新整块 Q13 forward/VJP 实现。历史 24 批实际词读取已经完成（21,201 checks），应纠正旧 running 状态；本轮未重新下载旧 238 MB 原档，且其 self-baseline 无性能增益含义。新 376-logit forward 与 6,408-word VJP 连接真实文本调用方，正式 buffer/loop/native 执行尚待进行。F64 两原子数值 ABI 与 400-state 全链仍有实现工作。

`agentd_owner/` 保存以 main `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` 为基线的独立补丁：真实长期 owner、后台只 prepare、最终当前性门后的 commit、提交后再次检查、实际 checkpoint 状态绑定，以及已提交输出和下游原错误的保全。七个行为测试源码已写，编译和执行待实际构建环境；这里没有将源码关系检查记作测试通过。

## 持续执行状态

三组共享 W 目标仍是原 equal-five、J-priority 与 NDU-only，原步长和端点判据已冻结。下一关键路径是完成明确缓存转移的 R 执行版本，取得十路完整回放和五列共享梯度，再分别构造候选并运行完整新 N2 端点。局部斜率、源码通过或原稿数量都不替代真实端点收益。

本轮交付同时保留成功、失败和待执行状态。全模态训练、真实部署采样、HIA 全状态原生执行和生产 backend 接线未被总括为已闭合；当前没有新定时续研任务。
