# 三项资格的真实 Colab CPU 运行：保留解析构造 R1 失败

2026-12-29，通过现有 HeptaRuntime / `hepta-compute` 路径，以一个 qiqian Colab CPU 请求执行三个固定入口。**相反极性 360 组和 theta-memory R5 的 42 项通过；解析目标构造 R1 在固定基准身份门处拒绝，整体失败。** 本目录保留这次原始运行，不用后来的修复覆盖它。

共同源码提交为 `32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5`。20 份文件从该提交逐份取回，与本地源码及只读材料字节一致；云端运行后全部摘要未变。没有调用旧 `theta_edit_selection` 的 select/evaluate 入口，也没有改写旧协议、权重、留出标记或结果。R5 原资格中已有的合成固定特征诊断按原入口执行，不构成新的盲测。

## 实际结果

环境：Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、Linux x86-64，断言未禁用。分配回执 accelerator=`NONE`，科学计算上限120秒，实际三个入口及导入共2.234679秒。没有安装或替换依赖，没有GPU结果或训练速度比较。

| 入口 | 结果 | 证据 |
|---|---|---|
| analytic R1 | 入口失败，未形成37项结果 | `compiler.py:100` 抛出 `ValueError: the declared frozen 151-rate baseline is required`；完整堆栈保留。 |
| opposed | 360组通过 | 值、状态Jacobian、通道Jacobian、时长Jacobian最大缩放误差分别为3.1094e-15、3.7475e-16、9.0979e-13、4.1343e-15；不变域、收缩与极性违例均为0。另有10个序列导数方向，最大误差4.3647e-11，7个非法输入拒绝。 |
| theta-memory R5 | 42/42通过 | 三个二进制舍入保持反例和实际更新范数反例均真实拒绝；完整逐项结果保留。 |

解析入口读取了冻结JSON的原有151个rates和权重，SHA与原版本一致。R1生产函数又调用本机 `baseline_grid()` 重算指数及归一化，并要求与冻结数组逐位 `array_equal`。本次拒绝说明rates或权重至少一组不满足该逐位门；未保存重算数组，因此不在此量化ULP差异或断言某个SIMD指令是原因。后续修复应将数值身份绑定到固定JSON及SHA，将公式一致性另列为有明确容差的数值检查，不改151值或最终正性／锚点门。

R5原结果的历史 `execution: local CPU F64` 字段保持原样；实际执行地点以外层回执为准。通过结果只支持各自标量数值和固定特征范围，不证明大模型学习、训练优势或HIA全图执行。

## 资源与终态

08:18 UTC实际查询返回Colab qiqian/tomas可用且各自active_runtime_count=0；sunfo有现有运行时，未采用；三个Kaggle账户均 `HTTP_ERROR`。ready只是时点观察。

本次仅用qiqian。08:21:47 UTC正式计划建立；allocate、bind、submit、run均confirmed，provider终态failed，结果仍完整生成。随后同一请求按原所有权路径收集，并只释放本次拥有的运行时：release confirmed，phase released，08:25:54 UTC状态为 `COLLECTED`。没有删锁、改路由器、接管他人运行时或轮换账户。

plan、execute、collect控制路径墙钟分别约16.073、180.004、14.117秒，包含控制器排队、分配、传输及观察，不能当作模型计算或训练时间。路由命令退出0表示终态观察/收集成功，不表示所有数值入口通过。

## 交付与复现

- `EXECUTION.json`：公开终态、实际资源规格、逐项结果及完整性回执。
- `RESULTS.json`：完整科学输出及失败堆栈。只把瞬时Colab作业目录前缀替换成 `<COLAB_JOB_DIR>`；所有错误、拒绝、数值和检查均保留。
- `stdout.log`、`stderr.log`：外层完整输出；stderr真实为0字节。各入口捕获的输出与错误堆栈位于 `RESULTS.json`，空外层stderr不代表没有失败。
- `SOURCE_MANIFEST.json`：20文件、运行器及精确提交源的SHA256。
- `job.py.gz`：精确提交源码，含20文件冻结内容；只有源码压缩包，没有重复日志压缩包。解压SHA256为 `ffa941965d091ee29b88f008293bff7e10c5d3a5cd1666366e064c6688e61cfa`。
- `driver.py`：运行器可读正文；冻结常量另在提交源码内。
- `replay.py`：在指定新目录复现，不安装包、不调整门限。
- `EVALUATION.json`：资源发现回执，去除无关账户指纹。
- `SHA256SUMS`：本目录文件摘要。

云端原结果245247字节，SHA256=`fecc2a29db00f8b3fd547051426fe96243b03788f6076d00f71ab118735c6468`。固定同一文件版本，在0、65536、131072、196608字节位置分块取回，各块和重组摘要均验证。公开结果SHA256=`a7027f1249650c1cce756e15c49628d3105c5ea3f759df05ca6f7aa3cf16a3c2`。原文及路由原回执在任务私有暂存目录保留；公开包省略无关nonce、runtime UUID、home前缀及控制器路径。

在已有NumPy/SciPy的环境复现，工作目录必须尚不存在：

```bash
python replay.py --work /tmp/hcsn-three-qualifiers-new-run
```

交付时未再运行该复现命令。本次不等同于GitHub Actions完整六节CI，也不改变其独立终态。
