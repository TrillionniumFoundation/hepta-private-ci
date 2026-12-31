# 金融反馈值场的 HIA 原生消费者（R11）

本目录把原已冻结的 157 叶金融反馈 FIELD 转换为 Q58 共享端点表，交给 HIA v9 的 readbuf/mutbuf 数值消费者。全部公式、样本、误差门和阶段预算已经固定。唯一实际构造和独立二进制检查已通过，详见 CONSTRUCTION_RESULTS_ZH.md；HIA source 登记当前为 UNKNOWN，尚未创建 context/candidate 或执行本算子原生面板。完整构造 ZIP 已按原字节公开，37 件成员逐件核 SHA；最终资源收据在 ZIP 外单独保留。

## 固定流程

1. 依据 EXECUTION_MANIFEST.json 核对 source commit 与全部文件 SHA。run_isolated.py 不带 --execute 时只检查输入和环境。
2. construct 阶段只执行一次 compile_field.construct 和一次独立 actual-byte audit，共用 60 秒科学截止、90 秒含归档总门。成功后保留实际 FIELD_Q58.bin、CONSTRUCTION、INDEPENDENT_CHECK、WORKLOAD、RESULTS 和最终资源收据。
3. 按 HIA_PLAN.json，用真实准备结果和固定源创建单个 context/candidate，执行 Core admission、一次 canonical shared emit、同实现 encoding check 和固定两案例 workload。全部真实请求、响应、保留回执、测量和完整费用账本另行保存；不采用生产 slot。
4. bind_build.py 只验证完整工具目录模式、固定原请求、原始 scoped checks、实际 ELF/表/回执字节与准备结果身份，生成 SERVICE_BUILD.json；它不重新构造字段或执行 native。
5. native 阶段对同一表/ELF执行固定有效点、12 个隔离 Core trap 负对照、宿主输入/制品身份负对照及四条实现路径计时。180 秒科学、240 秒含归档总门，失败保留，不改点集补考。

包装器的完整参数由 --help 给出；两个可复现入口为：

```text
python run_isolated.py --stage construct --execute --root SOURCE_ROOT --manifest MANIFEST --manifest-sha256 EXACT_SHA --field EXACT_FIELD --work NEW_WORK --archive NEW_ARCHIVE --provider-label ACTUAL_PROVIDER
python run_isolated.py --stage native --execute --root SOURCE_ROOT --manifest MANIFEST --manifest-sha256 EXACT_SHA --field EXACT_FIELD --build ACTUAL_BOUND_BUILD --build-manifest-sha256 EXACT_BUILD_SHA --work NEW_WORK --archive NEW_ARCHIVE --provider-label ACTUAL_PROVIDER
```

build_payload.py 只无损压缩这些冻结字节，供 HeptaRuntime 云端或已记录拒绝后的同源 CPU 回退使用。任何 UNKNOWN 只恢复原请求；已有工作目录拒绝重放。

## 可声称和不可声称的范围

THEORY_ZH.md 给出条件于所声明整数语义的系数量化、输入量化、Horner 舍入和 binary64 输出编码误差；independent_check.py 从实际二进制字段独立重算。原生有限点执行与这些数学界分别报告。完整多函数/缓冲区编译器精化仍不在当前 HIA 独立证明支持范围内。

这是值核。量化整数程序本身的 AD 不代表连续 g 的导数；片间和饱和端点不默认 C1；值误差不推出导数误差。本轮不增加梯度或 Itô 观测资格。详细边界见 EXECUTION_CONTRACT_ZH.md。

26,456 字节表与相同布局的 F64 数值表一样大。相对原 6,858,811 字节 FIELD JSON 的缩小主要来自移除文本/证明记录，不是同比例模型权重压缩。四条标量实现路径的计时也不代表强向量宿主基线或整网训练速度。

R8 的频率直接写入原件、旧任务编辑的失败，以及原 UNKNOWN posterior 请求均保留原身份。本目录不替代或重试它们。
