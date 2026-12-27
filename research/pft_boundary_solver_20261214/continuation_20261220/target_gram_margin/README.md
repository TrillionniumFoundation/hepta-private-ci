# Target-space Gram margin

本目录实现同一单位度量 margin QP 的目标空间降维及原参数列回拉。标准凸优化变换，不作新颖性宣称。当前只完成合成验证，尚未用新方法处理真实执行保存的矩阵。

`target_gram_margin.py` 是核心；`THEORY_ZH.md` 给出范围/能量等价证明及通信成本。`test_target_gram_margin.py` 的 9 项合成测试已通过，原始输出及源码身份见 `SYNTHETIC_TEST_OUTPUT.txt` 和 `SYNTHETIC_CHECKS.json`。

## 注册后运行顺序

Root 在发布前创建 `SOURCE_FREEZE.json`，包含：

- `files`：本目录冻结源码、协议、理论、检查证据的相对路径和 SHA-256；必须包含比较器、数值核心、协议，并同时绑定 `../output_margin/margin_qp.py` 的协议指定 SHA。
- `input_files`：`../output_margin/actual_run_v1/RESULTS.json`、`EXECUTION_RECEIPT.json` 以及固定 case_00 至 case_09 的全部 `*_margin_qp_candidate.npz`，均使用相对于本目录的路径和实际 SHA-256。
- `model`：固定模型目录内的文件名和 SHA-256，必须包含协议指定 SHA 的 `model.safetensors`；不能只绑定未被数值读头使用的配置文件。

Root 完成 GitHub 发布和远端 commit 核对后才执行一次：

```text
python -B compare_actual_matrices.py --model MODEL_DIR --output actual_matrix_comparison_v1 --source-commit PUBLISHED_COMMIT
```

比较器记录所提供的发布 commit；远端已发布状态由 root 核对，代码不会把本地 commit 的存在冒充远端发布证明。输出目录已存在即拒绝，不回放覆盖候选。

结果逐例保留原变量数、新变量数、原坐标约束、能量与提议差、F32 安装字值差、逻辑数字载荷和所有拒绝。它只读输出头字节以重建父 F64 logits，不加载模型，不运行真实 greedy，也不执行物理 owner。新数值候选不得直接继承旧候选的实际模型成功结论。

`new_model_loads=0` 指没有构造模型对象，不表示没有读取 checkpoint：比较器单独记录一次完整输出头读取的尝试、完成、耗时及 F32 元素数，以及十个候选 NPZ 的读取尝试/完成数。每个案例的父完整词表 F64 头乘法也单独计数和计时，整体 wall time 包含冻结文件哈希与输入准备。逻辑数字载荷不等于真实网络字节。
