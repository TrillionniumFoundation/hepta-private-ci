# 分支增量与七类职责的最新证据

2026 年 12 月 24 日，冻结于[当前研究当时的提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6b8b08222e6e492f95379e5d0233340667a39d89)。在[前一次清单](inventory_new.json)上又有两个分支增加、五个分支更换尖端，其中包括本研究分支。`main` 仍为 `c85ff8b89`，MEM 候选仍为 `0709c7d3d`。按清单逐树遍历的[结果](inventory_late.json)为 5,905 个分支、5,879 个不同尖端提交、5,843 个不同根树、92,263 个树对象、305,694 个不同叶对象 ID。有 Rust 文件的分支 5,902 个，有 HIA 文件的 512 个。含指定联合清单文件名 328 个，含指定信用所有者文件名 2 个，两种名字同现仍为 0。文件名统计不能判定等价实现不存在。

清单覆盖的是当时远端所展示的分支尖端，后续提交会改变这些计数。读取了此次变化中的研究源码与报告，对原来的两份重点源码映射进行了再次复算。其他分支以树和文件身份覆盖为主。没有逐行审核所有祖先版本、外部训练资产、未开放的评价集或全部二进制。

## 变化会不会改变工程选择

| 职责 | 新出现的对照 | 对当前实现的约束 |
|---|---|---|
| PERC | [事件语音复算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d57a605ffd125877dd2c2b4a43cea517ea162555/tools/hcsn/hx_strip_20261224/SHD.md)的可学习 HCSN、固定 HCSN、打乱顺序、LIF、泄漏 tanh、小型 Transformer 在官方测试集依次为 75.777%、75.786%、49.267%、64.894%、71.617%、79.452% | 时间顺序有大幅贡献，可学习合约没有显示优势。保留共享感知端口，同时保留小型注意力强基线与固定合约 |
| MEM | [撤回与依赖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d238a199be63151587ee3ad2be1692581de8ac50/research/cell_utility/ROUND4.md)显示固定表示可逆扣除，但改变词典和校准的持有人离开时必须重建依赖 | 把词典、校准、编码器、经验与参数版本作为有向依赖图保留。只删一行样本不足以还原曾由该样本决定的表示 |
| PRED | [文字和声音的受控动作识别](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e94e93a5f4c27d619ef90404e9eab603e45a39a/experiments/multimodal_output_portfolio/joint_feedback_20261224/ACTIONS_ZH.md)中，视频内受限比较仅 7 人、35 条，声音首选约 30.00%，均匀机会 30.26% | 模态信号要在相同上下文内检验。组合效用的提升不足以确定各模态的边际贡献 |
| CTRL | [最新 96 维方向](E96_ZH.md)通过三个种子、24 个字值组合的线性符号复核，最小相对余量全部出现在 MAC 行 | 在参数真实写入前保留原参考方向、舍入位移和逐行费用上界。价格、像素和模型实际端点的非线性验证独立进行 |
| ACT | [分流迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d238a199be63151587ee3ad2be1692581de8ac50/research/cell_utility/transfer_domain/recursive/SHIFT.md)旧规则仅过 6/11 个新面板，四个无用户流程损失达 36 至 55 个百分点。[双边核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d238a199be63151587ee3ad2be1692581de8ac50/research/cell_utility/transfer_domain/recursive/BILATERAL.md)允许拒绝切换 | 必须同时检查原路由和接收端是否覆盖该请求，拒绝切换的行动单独记录 |
| VERIFY | [最新同意分流](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d238a199be63151587ee3ad2be1692581de8ac50/research/cell_utility/transfer_domain/recursive/AGREEMENT.md)过 16 个面板，知道切换次数的随机对照的期望也过线。共用 93 个任务。新[诊断工件分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a6673c4d05cc985df642cba4a23e771b3f77567/docs/public-diagnostic-artifact-boundary-v1.md)涉及输出范围 | 校验行动是否确有增量价值。把吞吐、切换次数、选择身份、失败和最终收益拆开，内部原件与公开汇总分开 |
| LEARN | [两代完整对照](TRANSFER112_ZH.md)的 96 次拒绝都避免了当批退化。[第二个城市](SEOUL_ZH.md)上动态分配输给同容量后验和全分组 | 优先独立干预信息表示、状态容量和更新器。对同一目标和任务重放实际被拒候选。不能把正确拒绝次数写作后代收益 |

[新增运输账本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/11ef31d616f62660ba0169cc513dabb442c92ed6/experiments/multimodal_output_portfolio/joint_hepta_20261029/v3/ndu_llm_confirmation)的本地标记进程测试通过 4 项。细胞效用分支的 recursive 单元测试在补齐包路径、数据清单与输入文件后通过 20 项。语音结果使用原分支 `check_shd.py` 核对清单和三组结果并复算表格，未重新训练。这些测试不涉及实际外部动作。其他分支结果引自所链接的研究记录。

## 清单复核

在具有[基础清单](refs.tsv.gz)、[第一次变化](refs_delta.json)和[此次变化](refs_late_delta.json)所需 Git 对象的克隆目录内执行。`R` 是本研究目录的绝对路径。程序按快照逐对象读取，缺件会停止，不能用今日的新尖端代替原对象。

```sh
python3 -B "$R/refresh_inventory.py" --late --sources
```
