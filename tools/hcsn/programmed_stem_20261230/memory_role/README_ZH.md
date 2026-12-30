# MemoryRead 五项同窗测量与原生消费

**在预先冻结的 512 个离线查询上，原生策略返回 Pass。** [窗口与协议](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0204e687871793455b364c90abf918645f929b2a)先行提交。输入来自 264 个真实分支头，年龄、到达次序和过期条件均为实验设置。独立编写的直接筛选程序同为 512/512。没有额外任务收益、独立第三方验收或生产放行。

[panel.py](panel.py) 复核并展开 [Git 清单](../history_audit/HISTORY_ZH.md)，选出同一路径多份真实内容的 64 组及 128 条单值路径。每种内容取排序最小的一份提交来源。输入只含路径标识、来源、Git 对象号和年龄。地址候选由宿主提供。角色从每题的至多六个版本中选取、拒答或报冲突。它不负责从自然语言召回文件、不证明外部提交身份。

## 从事件到决定

[main.rs](main.rs) 直接连接 [固定 Hepta 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs) 的 Cell 接口。构造方法改自同一提交的 cell_test_support.rs 和 cell_role_journal_tests.rs。实际编译为普通程序，使用[原始 97 个模块](../neuron_consumer/SOURCE.json)。相邻构建器的临时 Cargo 项目另列既有推理库的直接依赖，锁文件包版本不变。初次编译漏掉此项，在取得任何结果前修正。

1. Memory 族经 bind_role 绑定 V2 定义、角色、窗口和参数。CellPartitionOwnerV1 在进程内登记完整角色。执行 prepare、infer、decide、commit 后重复请求。512 次重试均返回原收据，实际模型调用仍为 512。每次提交前证据读取都被拒。
2. 按来源去重，同内容取最大剩余强度。六个通道交给 [8 行整数权重](field.json)。SparseConfig 完成 top-1 稀疏竞争。查询间的时间项设零，状态检查点前后相接。一轮的 5,609 次 HIA 标量调用含按胜出地址重建来源。无 GPU 或反传。
3. [评分器](observe.py) 按年龄小于 5 的集合独立求真。首轮完成全部决定后才评分。第二次运行绑定同一观察报告，要求决定和收据链与首轮完全一致。宿主把每次操作摘要、回读、先前链和角色证据纳入下一项。原生 check_role_metrics 直接校验末项及观察工件，聚合结果经主机计算覆盖整段链。
4. RoleMetricAcceptancePolicyV1 在同一画像下判定。两个校准误差和容忍上限都按最坏百万分值填写。资源和校准数据为合成测试边界，未做物理计量或概率校准。两个主体标识不同，仍由同一研究方构造。所有判决和观察均无执行权。

## 参数界与观测

Q 为 2 的 24 次方。以 Q 为初态，向零插值一半。归纳得年龄 a 的强度为 Q 除以 2 的 a 次方再向下取整。要求年龄 0 到 4 有效、5 起失效，整数阈值恰可取闭区间 [524289,1048576]。采用上端点。令输入位为 x，总活跃数为 s，第 i 个返回行的分数是 2xᵢ−s，冲突和拒答行分别为 s−1、1−s。截断到 [0,1] 后恰有一个正分。[数值复算](derive.py) 穷尽 64 种掩码并调用 HIA 核对边界，见 [结果](BOUND.json)。可信年龄由宿主提供。

[策略结果](METRICS.json) · [同窗对照](OBSERVATIONS.json) · [全部判决与链](READS.json.z.base64)。召回 256/256，冲突 128/128，新鲜度 192/192，拒答 128/128，来源 256/256。分母有重叠。只看首个或最后送达均为 128/512，忽略时间为 192/512，重复送达重置年龄为 448/512。

改变观察工件、让提议者同时充当评估者、缺少指标、换窗口或引用未提交操作均被拒。把第一项样本量改为 1，策略报告证据不足。把第一项值改成零，结构与绑定检查仍通过，阈值策略失败。真实结果取决于独立核验。

## 复现

使用 Python 3.12、NumPy、Linux x86-64、已缓存固定依赖的 Rust 2024 环境及完整检出中的 HIA 三件。CHECKOUT 指固定主干检出根。可将第三条的源参数改为 --fetch 获取固定公开原件。

~~~sh
python3 -B observe.py
python3 -B derive.py | cmp - BOUND.json
python3 -B replay.py --source "$CHECKOUT"
~~~
