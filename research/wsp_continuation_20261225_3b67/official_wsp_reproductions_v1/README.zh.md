# WeightCode SCAN 与 WeightLoop：实际复现、成本与范围

两项预先冻结的官方入口均已单次完成，原源码、输入与依赖前后哈希一致。WeightCode SCAN 成功重建公开记录中完全相同的子模型并复现其测试数字；WeightLoop 完成原记录算术 R0 和固定合成机制 R1。没有调用外部 LLM、改动原 forward、换模型、改变菜单或科学重试。

这三个结果的证据等级不同。SCAN 是实际参数程序和模型前向复现；R1 是一个固定合成例子的实际求解与重载；R0 只复核已保存表格。它们均不是本次 HeptaTrader 的交易收益，也不替代 Hepta NDU 的未闭合质量门。

## 1. SCAN：257 个标量，精确重建原子模型

执行源固定为 `Gen-Verse/Weight-Intelligence@1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b`。输入为官方 HF revision `4c27541829737b8a4c438634d12792043409706d`、SCAN commit `c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f`，原始 forward、kept program、split builder、patch 限制与算序保持不变。[官方源码](https://github.com/Gen-Verse/Weight-Intelligence/tree/1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b)

| 项目 | base | 编辑后 |
|---|---:|---:|
| 新命令正确数 | 0 / 2,568 | 2,563 / 2,568 |
| 新命令 exact match | 0% | 99.80529595015575% |
| 旧命令正确数 | 996 / 1,000 | 996 / 1,000 |
| 旧命令被修正 / 被破坏 | — | 0 / 0 |
| 真实变化标量 | — | 257 / 803,975 |
| 原始子模型身份 | — | canonical SHA 完全一致 |

canonical child SHA 为 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`，sealed test SHA 为 `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a`。完整原官方结果和包装器结果都保留；公开官方结果仅去除了一个私有解释器路径，并有精确映射收据。[执行结果](weightcode_scan/RESULT.json) [官方结果投影](weightcode_scan/OFFICIAL_RESULT.redacted.json)

编辑只有三处语义坐标：jump 输入 embedding 行、I_JUMP 输出行和一个输出 bias。程序把 jump embedding 置于三个已训练 primitive 的中心，用对应三个输出行的平均构造 I_JUMP，再用完整旧语法的模型响应确定 bias 下界余量。编辑机制利用了可识别的 token 与 readout 结构，且做了大量前向探测。它不是一次盲目的 257 维向量猜测。[固定程序](https://huggingface.co/datasets/Boom5426/WeightCode/blob/4c27541829737b8a4c438634d12792043409706d/records/sessions/s9be29c2c302e4daa/final/centroid_meanrow_floor.py)

“旧集合 fixed=broken=0”说明正确性指示没有改变；这不证明四个仍答错的样本的完整错误序列也逐 token 相同。原官方入口在内存中应用 patch 后评估 child，落盘保存原 student、deltas 与 derived patch；不能把落盘的 base `student/model.npz` 误标为已编辑 child。参数内容的 canonical SHA 与 NPZ 容器 SHA 也分别记账。

## 2. SCAN 的完整前向与实际物理成本

| 原始路径 | 样本行前向 | 顶层 forward 调用 | 内部 512 上限分块 |
|---|---:|---:|---:|
| experience 组装 | 65 | 2 | 2 |
| 编辑程序探测 | 15,195 | 10 | 31 |
| base / child 最终评估 | 7,136 | 8 | 16 |
| 合计 | 22,396 | 20 | 49 |

以上为固定源码推导计数，没有添加计数器或额外 forward。算法实际调用路径和输出不变。无模型 backward、无有限差分；但“无梯度训练”不等于“零模型计算”。[固定协议投影](weightcode_scan/PROTOCOL.public.json)

实际包装器总 wall 为 **202.0721687239129 秒**；其中官方入口含缓存准备、编辑与评估为 **201.0203363879118 秒**。父进程 CPU 为 **129.631087924 秒**，子进程 CPU 为 **238.72056600000002 秒**。官方 driver 用保存的真实 monotonic clock 报告编辑 `update_s = 126.44337286800146` 秒；程序可见的 `virtual-v1` 时钟与这个物理计时不同。父/子峰值 RSS 分别 559,040 / 497,448 KiB，不能相加冒充同时进程组峰值。[执行结果](weightcode_scan/RESULT.json)

运行请求为 4 CPU quota、MemoryMax 2 GiB、父 AS 16 GiB；原子进程仍是 4 threads、AS 8 GiB、300 秒 wall。AS、物理内存与请求的 cgroup 限制分开报告，未声称测得运行中 cgroup enforcement。静态成本、成功科学耗时、环境准备和历史程序发现成本均分开列出。

历史 LLM 会话包含 58 turns、51 cells（2 次错误）、3 次 check、约 1,860.065 秒与记录的 $5.1135194，未在本次重新执行。该程序已经经过历史选择，并使用已知语法生成编辑输入，不能将本次复现视为新独立泛化测试。原 audit 还有六个动态代码可见性软标志；本次的原源码与真实参数身份检查不能替代对历史全过程的无违规证明。

## 3. WeightLoop R0：只验证原表格算术

官方提交为 `limengran98/WeightLoop@cbd76b57e6ecfc0be0fda3c797146cb06e82f7be`。原 `scripts/reproduce_tables.py` 的一次标准库执行核对了 17 个载荷、4 个主比较、8 个最终行、12 条原生更新记录和 24 条 feedback stream 记录；functional / sequential / RNA 汇总误差均在原门内。wall 0.030272413976490498 秒，0 模型导入 / forward / fit。[原 R0 结果](weightloop_r0/RESULT.json) [官方源码](https://github.com/limengran98/WeightLoop/tree/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be)

原表格的相对误差下降范围 5.103674288318014%–18.558200416929278% 是保存记录里的数字，不是四个原生模型在本会话的新测量。公开源码没有提供四任务的完整原始 checkpoint、feedback 和 native adapter，R0 不填补这些缺件。

## 4. WeightLoop R1：实际合成求解与重载

原 `feedback_demo.py` 保持 seed 17、75 条 feedback、150 条 query、12 个 recipe、3 folds 和选择 seed 2026110917。所有 recipe 的 feedback 选择先完成，再评价 query。唯一选定项为 `output_lambda0.1_radius1.0`，实际改变 128 个参数，保存后在同一 forward 重载的最大误差为零。[原官方报告](weightloop_r1/OFFICIAL_REPORT.json)

| 保存的 query 指标 | original | updated |
|---|---:|---:|
| MSE | 0.00464080644959493 | 0.001958806046622593 |
| BU20 | −2.9309776663353133e−16（约零） | 0.8476527138439386 |

实际包装器 wall 为 **0.7212228248827159 秒**，官方入口 wall 为 **0.16342805605381727 秒**；CPU 0.527053718 秒，峰值 RSS 72,292 KiB。模型 autograd 为零，但菜单的 multilayer 分支使用有限差分，不能称整个方法严格无梯度信息。按预先冻结源码口径，本次选中输出分支共 36 次 fold proposal + 1 次全 feedback refit、55 次 ridge solve、57,600 个有限差分行求值，全部响应行求值共 62,775。[执行结果](weightloop_r1/RESULT.json) [协议投影](weightloop_r1/PROTOCOL.public.json)

这里没有同信息 Adam 对照；上游也没有这个 demo 的历史输出参数 SHA。我们保留本次真实原权重、feedback、updated 参数和完整 13 条 trial，但不声称这些参数重建了某个未公开的历史字节对象。

## 5. 新发现的 R1 退化边界

六对匹配 λ / radius 的 output 与 multilayer 指标完全相同。原因是原输出权重全零，而每次 proposal 都先从这一原模型计算 hidden 有限差分，再解 output。函数对 hidden 方向的响应因此恒定，有限差分矩阵为零，hidden ridge 更新也为零；后续两个 scope 进入相同的输出层求解。选择器按严格改善更新 best，较晚的相同 multilayer 结果不会替换已选 output。

这个例子验证输出层求解、feedback-only 选择与重载；它不能验证有效的非零 hidden 敏感度定位、多层联合修复或四个原生任务的质量。有限差分虽然退化为零，执行成本仍然发生，不能删去。[完整只读推导](R1_ZERO_READOUT_DERIVATION.zh.md)

## 6. 环境失败保留和复现边界

官方 NumPy 2.5.4 wheel、CPython 3.14.4、926 RECORD 载荷和实际 OpenBLAS/NumPy module identities 均被绑定。准备过程的 q1 下载超时、q2 严格 startup 门失败和 q3 import-only 成功全部保留；原失败未改写为成功。q3 只识别正常系统 `sitecustomize` 的真实身份，没有禁用启动、删除模块或换版本。科学入口只封存本任务新建 venv 的权限，原 mode 留档、字节不变，避免官方 `-I -u` 子进程产生缓存写入。[环境摘要](ENVIRONMENT_AND_FAILURES.public.json)

公开 source / guard 都是实际执行的原字节。带主机路径的协议与官方 SCAN result 是明确标注的公开投影；`PROJECTION_RECEIPT.json` 绑定原 SHA、公开 SHA、替换次数和字段，投影从未执行。私有完整包保存实际原件、原模型和输入、子进程输出、参数 delta、环境失败、所有 before/after 清单与可信终态。没有为整理交付新增模型或训练调用。

对 Hepta 的可迁移结论是：语义坐标和可观察反馈足够明确时，可构建可审计的参数程序；但定位和执行成功不能替代独立 NDU 质量验收。真实状态表示、Reset/First-Passage、Call/Put、Belief 与 Continuation Q 的改动仍须遵守自身信息、成本和风险合同，不能用这两个官方示例的收益替代。[方法解释](METHOD_INTERPRETATION.zh.md)
