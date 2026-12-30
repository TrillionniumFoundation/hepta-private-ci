# 后续 CPU CI 成功回执

读取时间：2026-12-29 09:09:34 UTC。这里只补充实际已完成的 GitHub 执行，不重新运行数值实验。

| Run | 源码提交 | 实际结论 |
|---|---|---|
| 52479358365 | `193fac522012845a52d255392e8d704cff3b25d2` | completed/success，theta R5 可移植负对照的四模块版本 |
| 52480307703 | `32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5` | completed/success，包含相反极性和解析 R1 的六模块版本 |
| 52483398639 | `707912548aa705b49e1f7451bd194346991e4b6e` | completed/success，包含解析 R2 的六模块版本 |

三次 job 的安装、数值资格和 artifact 上传步骤均已完成并成功。前两次取得 run、job 和 artifact 元数据；最新一次额外下载原 artifact，读取其 `SUMMARY.json` 并核对全部执行输入身份。

## 最新六模块结果

环境为 NumPy 2.2.6、SciPy 1.15.3、Torch 2.7.1+cpu；`cuda_available=false`。运行器记录的数值资格总用时为 7.188347973999981 秒。

| 模块 | 最新 artifact 记录 |
|---|---|
| 原 Torch long-duration 单元测试 | 4 项，0 failure，0 error |
| HX renewal | all_checks_passed=true |
| theta memory R5 | checked=passed=42 |
| HX readout | all_checks_passed=true |
| 相反 Call/Risk 极性 | all_checks_passed=true |
| 解析正权重 R2 | checked=passed=41，all_checks_passed=true |

整体 `all_sections_passed=true`。18 个执行输入的 SHA256 全部匹配：17 个对照本地冻结文件，`observable_readout.py` 在局部 checkout 中不存在，按同一固定 Git 提交读取后重算 SHA256 匹配。该核对不把局部缺失误记为源码不一致。

## 完整性与范围

最新原件为 [success_run_52483398639.zip](success_run_52483398639.zip)，202,898 字节；GitHub artifact ID 为 18129971614。下载字节 SHA256 与 GitHub 返回的 digest 一致：

```text
2a10e8b011ba60b7a89947751650f0e8bf675a3150013ac7cfad6e9da23d7b1f
```

[SUCCESS_CI_20261229.json](SUCCESS_CI_20261229.json) 保存三次 run/job/artifact 元数据、最新摘要和逐个源码身份。原始失败 52471737049 及其压缩包继续保留；其 theta 三个舍入负对照失败由 R5 夹具修复，生产 `memory.py` 和数值准入门不变。

上述六模块不包含后续新增的随机 renewal lift 或 entropic count-risk 算子。各模块的本地专项验证和后续工作流需分别记账。CPU 执行不产生 GPU、HIA 原生、模型语义质量或训练加速结论。
