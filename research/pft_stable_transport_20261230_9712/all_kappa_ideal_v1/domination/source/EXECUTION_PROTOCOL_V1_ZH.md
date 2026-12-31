# 完整理想 κ 族的只读支配审计：执行协议 V1

## 状态与数学范围

核心理论、纯 Fraction 审计、文件绑定层、真实 operator 入口已经完成合成资格。root 已全文审阅 THEORY 与核心，未报告数学阻断。**本包尚未读取实际 NPZ、执行实际支配审计或创建新权重。** 实际请求需另行冻结，并由 root 审阅文件绑定源码后进行唯一一次只读执行。

本审计固定既有 a₀/a₁/v/w/C/D、parent、gauge 与完整 Gram。在全域 [0,1] 检查 hⱼ(u)≥−wⱼ(g₀ᵥ+ug₁ᵥ)/gᵥᵥ，其中 0 只用于连续性检查；能量定义域仍是 (0,1]。gᵥᵥ=0 使用 κ 无关性分支。结果不包含新 scalar 求解、新模型候选或 forward。

## 1. 执行文件和原件复用

执行闭包为 `kappa_domination.py`、`kappa_adapter.py`、`kappa_runtime.py`、`run_kappa_audit.py`、`run_kappa_operator.py`，以及下列逐字节复用的三个既有文件。原 uniform 文件未修改，新目录副本与原件 SHA 相同；runtime 的固定 pin 另行校验副本身份，即使请求自带的 freeze 重新写了 SHA，也不能替换这三个 helper。

| 文件 | 复用 SHA256 |
|---|---|
| uniform_io.py | 189c562d3b65e11a86d746196ce9eb2cfc80e175c43924de8d15d31644bf0751 |
| uniform_exact.py | 2b80f8490bf7890c108975b5d7d91d0cf5728d64ab9fec5721524f69fba9dcf3 |
| uniform_evidence.py | 6f76dce88ee04b3aa95d2ff809a02fa24319c68b94c0e71eaf2127fe1576fbe0 |

固定核心 SHA 为 9e975571133463e30a3a5005aefd0b2c1170a0046a47aac8a49b039d6e27878e；核心没有在作者资格后修改。继承的三个 source freeze 仍为 original ee21f45e…、global c3dc7e2f…、strict a982c6b4…；完整值在 runtime 及本包 source freeze 中。全部 26+26+18 个来源文件与三个 manifest 在审计前后核验。

## 2. 请求与读取范围

请求恰有四个键：

```text
schema: "hepta.kappa-domination.request.v1"
source_roots: {original: absolute_dir, global: absolute_dir, strict: absolute_dir}
artifacts: {input, analytic, coefficients, input_manifest, analytic_manifest,
            candidate_manifest, global_public, global_witness, strict_public, strict_witness}
dimensions: {feature: integer, selected: integer, constraints: integer}
```

每个 artifact 引用均为 `{path:absolute_path, bytes:integer, sha256:full_lowercase_hex}`。角色和路径可直接沿用已绑定 uniform 请求，修改 schema 后重新生成本协议的请求身份；旧 freeze 不能当作本协议的执行 freeze。

实际 **仅两次 np.load**，角色依次 analytic、coefficients，所用成员依次按名称排序读取：

| 归档 | 解码成员 | 不读取 |
|---|---|---|
| analytic | C、D、original_selected_head | 其他成员只绑定完整 archive SHA 和 roster |
| coefficients | a0、a1、v、w | q0/q1 等未用成员只绑定 archive SHA 和 roster |

两份完整归档均先核验文件大小/SHA 和完整 ZIP/NPZ 成员名 roster，再只解码 7 个成员；这些数组的 dtype、shape、bytes SHA、finite 和前后不变性均校验。`input` 引用用于继承身份链，本协议不打开 input NPZ。input.head→构造 right[:,0] 的物理映射继承自同一冻结 global 构造与 strict 审计：前者检查 analytic.original_selected_head 对应 input.head 选行，后者独立核对 right 首列的逐位映射。新审计又检查 coefficient.w 与 analytic.original_selected_head 逐位一致、所有选中 w 非零，以及固定 selected_rows 身份。

`uniform_evidence.bind` 保留完整原/新 artifact 表、十字段 parent id、other8、strict public/private 对应、90 项来源表、原 scalar 域与上下界及候选 u 的一致性检查。新审计不重新执行这些旧实验；本协议公开标记哪些事实继承、哪些重新计算。完整原件不存在可验证身份链时，不能仅因已有路径或成功状态字符串而跳过。

## 3. 新计算和数据隔离

从 a₀/a₁/v/w 的 F64 位模式转换成共同 dyadic 整数单位，重新计算全部 9 个 Gram 条目和 c=Σw²，与旧 solver witness 逐项精确比较。交叉项不丢弃。C/D 每个 F64 值被精确提升为 Fraction，组装 α=6−C、β=−D。不得对新能量线的有理系数做 F64 舍入。

Gram、norm 和矩阵转换继续使用既有 exact helper 的 16384-bit cap；随后核心再次按自己的 8192-bit cap 验证全部输入和每次有理运算结果。二者是明确的不同阶段上限，不互相扩大。核心固定 768 列、43 条显式线另加隐式零；本协议不修改这些限制。

只调用 `audit_domination(...,Fraction(0),Fraction(1),c=c,trace=owned_trace)` 一次。前后身份验证不重复计算支配。私有 witness 保存完整 Gram、新能量线、逐列最小 slack 与正 u 反例；公开结果只保留聚合数学结果、身份、计数和成本。私有 witness 的 bytes/SHA 由 runner 关联到公开结果，operator 再核验其身份。

## 4. 完成状态与失败语义

三种数学完成状态均允许 operator 成功收尾：`domination_holds`、`domination_violated`、`kappa_energy_independent`。第二种明确表示 **不能迁移旧理想下界到全部 κ**，不是进程失败；公开 `all_kappa_ideal_lower=null`，保留违反列的私有正 u 证据，不自动启动 solver。

另外两种状态在完整 [0,1] 域成立后，才设置 `old_ideal_lower_transferred_to_all_feasible_kappa=true`，并无损复用旧 ideal L。它仍是理想实数族的下界，不把原 F32 实际候选改称全参数全局最优。

错 schema、源码/请求 SHA 不符、缺失来源、Gram/w 错配、未声明成员、非有限数据、bit cap、后置文件/数组改动均拒绝。发生后置身份失败时撤销已计算的迁移标志和下界。partial trace 保留已尝试/完成的归档、成员、精确算术及核心工作；硬终止或输出写入失败可能来不及序列化，operator 将完整子结果标为缺失并保留工作未知，不自动重跑。

operator 要求两次归档调用、全部 7 个所用成员完成、一轮数学调用完成、前后身份不变、私有 witness 身份一致及正确的域/真假类型；仅有 exit 0 或成功字符串不够。固定一个子进程，无重试；超时或中断会 kill/reap。

## 5. 固定运行门与成本

实际 profile 为 1 CPU、各 BLAS/OMP 线程变量 1、RLIMIT_AS 512 MiB、RLIMIT_FSIZE 8 MiB、CPU/wall 180 s，Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0；runner 读取实际 affinity、环境变量、软件版本和 soft/hard 限额。版本/限额不符在实际数组读取前拒绝。

实际执行 freeze 的 schema 为 `hepta.kappa-domination.freeze.v1`，包含完整执行源 `files`、本次 `request` 的 bytes/SHA、精确 `profile`、`upstream_source_freezes` 及通过的合成资格绑定。入口为：

```text
python -B run_kappa_operator.py --request <request.json>
  --freeze <execution_freeze.json> --freeze-sha256 <exact_sha>
  --out <new_output_directory>
```

operator 的 wall/CPU/RSS 包括整个子进程的 imports、两次 selective NPZ 解码、精确 Gram/线组装、支配计算、hash 和序列化。内部阶段成本嵌套其中，不能相加。未独立计量总逻辑/物理 I/O，两个字段保留 null；完整归档文件大小不是 I/O 测量。

## 6. 已执行的资格及其边界

纯核心一次作者资格：12/12 组，实际 49 次入口=35 成功+14 预期拒绝；48 份 trace 记录，另 1 非空 trace 在入口拒绝并保留原 dict。原输出和源字节不改；详细计数说明见 BINDING_DESIGN。

绑定层一次资格：11/11 组、11 次真实 adapter 调用（全部仅 tiny synthetic 归档），3 成功、8 预期失败；另有 4 次 mock operator 调用。覆盖两归档恰好 7 成员、input 不读取、gvv=0、支配通过/违反、private/public 隔离、来源和 full Gram/w 错配、成员 roster、非有限值、bit cap、后置变更、复用 helper 的不可替换 pin、错误结果真假类型、缺少解码和超时不重试。没有重跑原 12 组核心资格。

真实 CLI 拒绝控制一次：冻结合法源码和请求身份，但故意用非法 request schema。真实 operator 启动真实 child，经过 imports 和完整 profile 门，再在 file-audit validation 拒绝；NPZ 调用 0、file-audit 引用读取 0、核心调用 0。它是入口资格，不是实际支配实验。各份真实成本和完整源前后 SHA 位于各自结果及 operator receipt，不能混入模型实验成本。
