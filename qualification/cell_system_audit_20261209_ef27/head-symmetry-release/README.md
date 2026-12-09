# JE=0 头部克隆释放：冻结研究与原始结果

本目录保存一次固定 GRU 微型构造、五个实验臂和五次实际 Adam 更新的原件。有效的 `JE=0` 扰动在实数代数上保持所有初始嵌入状态的 logits，随后产生不同头部梯度、参数和激活；零扰动、softmax 公共方向和 batch 相消对照保持对称。递归状态克隆差仍为零。该结果只关闭头部克隆释放的局部机制缺口，不证明函数类可辨识维数扩大、retention、任务收益、七种职责收益或 RSI。

## 精确原件

`kaggle-evidence.tar.gz` 为 182846 字节，SHA256
`6a7d337e1e77c90fa9cb7f1b60f112dbc0e3ba354b87c463786b0ed7beef4799`，包含 31 个成员、25 个常规文件。完整输入、参数/梯度/矩数组、原 vendor 源码和 worker stdout 均在 tar 中；`original-records/` 只是便于审阅的选件。

入口 `source.py` SHA 为 `c0084d254412a0ac7c5dd5358b2f92c12d90f86f24a8fa8e9fc801249283524b`；原数值源 commit 为 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8`。协议 SHA 为 `37749921b59faabeb2e461954fb8815058053b1de48e7068245dc0603408deae`，代数说明 SHA 为 `0894d8bd625ba2a5e80daa5968b62b6f5df529774f264de2ae3521574ec9bf7c`。

实际 Kaggle 环境为 Python 3.13.18 / NumPy **2.1.3**，不满足仓库 NumPy 2.3.5 pin。这是冻结协议允许记录的跨版本研究观测，不能写成正式仓库 CI 通过。

解包到新目录可运行事前纯原件核验器；该核验器不导入或运行 Hepta 模型：

```sh
mkdir /tmp/hepta-head-release-original-review
tar -xzf kaggle-evidence.tar.gz -C /tmp/hepta-head-release-original-review
python3 verify_artifacts.py /tmp/hepta-head-release-original-review/head-symmetry-release-attempt \
  --report /tmp/hepta-head-release-review.json
```

原 worker 232 项检查通过，事前独立算术核验器 1247 项通过、0 失败，含五次 70 位 Decimal Adam 重建。`INDEPENDENT_KAGGLE_VERIFICATION.json` 和第二读取者的 `SEVEN_CELLS_READONLY_VERIFICATION.json` 完全同字节、同 SHA `814fe90e3d51c4bd4b40a88e9d7a1d66eae487b3fb0076320b1fd8d6c780661a`。它们是同一个预先冻结核验器的两次读取，不是两次科学实验或两套独立核验实现。

有效臂更新后**减去固定 E** 的 T 参数子空间残差为 0.002999999750890618，bh 克隆差为 0.005999999501781236，零历史/action 的头激活差为 0.00599998150185052。直接使用未减 E 的 0.125 残差会把初始化插入的扰动误认作学习分化。完整限定和各对照见 `RESULTS_SEVEN_CELLS_REVIEW.zh-CN.md`。

## 阶段与计算记录

`REGISTRATION.json`、`protocol.json`、`PRE_EXECUTION_README.md` 保留事前历史字节，其中未执行/未打包字段描述当时状态；`EXECUTION_PLAN.json` 记录随后授权打包，Kaggle `LAUNCH.json`、RESULT 和原件才记录实际执行。不能覆盖事前文件来伪造其时间顺序。`review_v1/` 是更早的纯代数版本，其模型执行数为 **0**。结果分析是事后解释，不能称为新的预注册或新增确认样本。

`lifecycle/` 保留最初 Colab plan 发起元数据、取回的 plan stdout/stderr、Kaggle 实际 execute 发起元数据、首次 collect 超时 stdout 与成功 COLLECTED stdout。Colab 原文为 `NO_READY_ACCOUNT`，内层 blocker 为 `EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING`；停在 plan 阶段，未 execute，模型执行数为 **0**。collect 超时属于收集阶段，不等于已完成科学 job 的数值失败。此前 Kaggle unknown fence 若没有可定位原始记录，不能据此断言另一次执行数为零或编造原始日志。

实测为 5 次 Adam、12 次完整 BPTT、83 次 head、17 次 coarsened loss、171 次 recurrence step。独立任务收益样本为 **0**。launcher 加 reaped child CPU 为 0.910038541 秒、wall 为 1.294097720 秒；worker 已嵌套在内，不再相加。该范围排除最终 tar、云准备和传输。

`COPY_MANIFEST.json` 绑定初始策展快照中复制文件的来源、长度和 SHA256。其后追加的 `posthoc_functional_analysis/` 由 `POSTHOC_COPY_MANIFEST.json` 单独绑定，原 COPY_MANIFEST 保持原字节。事后分析与独立 stdlib 核验分别限定精确实数宽度及指定 parent 的局部方向，不覆盖原冻结实验验收项。原件、协议、数值源与阈值没有变动；本目录没有 CI、merge 或 adoption 权限。
