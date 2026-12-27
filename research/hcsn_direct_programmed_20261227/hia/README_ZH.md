# HIA 双状态 renewal 原语：实际原生执行和未合并 v11 路线

日期：2026-12-27。本轮交付了已经编译、已经执行的 HIA Q30 双状态数值原语、CPU 适配器与真实 receipts。完整 0.1B、0.5B、1B 模型的矩阵、门控、读出和角色系统仍在外层模型；这里不声称整个 foundation model 已经以 HIA 原生执行。

## 实际完成的结果

先读取所选 x230 HIA 服务的真实 manifest、语言和 backend profile，再通过原有 artifact/context/candidate/verify/emit/evaluate 工具完成源保留、Core admission、直接机器码生成和隔离原生执行。没有采用生产 slot，没有变更部署语言版本。

| 检查 | 实际结果 | 证据 |
|---|---|---|
| Core v8 admission | proved；精确 Core 通过已安装 checker | `receipts/core.verify2.report.json` |
| 编译 | hia-direct，Linux x86-64，共享 ELF 13,808 字节，机器码段 2,155 字节 | `receipts/emit2.report.json`、`receipts/build2.receipt.json` |
| 工具链 | 未用 LLVM、C/Rust codegen 或外部 assembler；GNU ld 只链接直接生成的 object | 同上 |
| encoding check | proved；同一实现重生成及链接得到相同字节 | `receipts/native.verify2.report.json` |
| 独立 native refinement | **unsupported**，不能计作闭合 | 同上 |
| x230 原生正常输入 | baseline、candidate 各 400/400 返回，无 mismatch | `native_summary.json`、`receipts/native_runs.projection.json` |
| x230 原生异常输入 | baseline、candidate 各 13/13 SIGABRT，returncode=-6，全部确认终止 | 同上 |
| 独立本地加载同一 ELF | 400 个返回样例完全匹配整数 oracle | `native_feedback_validation.json` |
| 真正的原生反馈链 | 256 步，下一步使用上一步真实原生返回值；每步匹配整数 oracle | 同上 |
| 256 步与宿主 FP64 流的最大绝对差 | 5.377349232560391e-9 | 同上 |

413 是每个 run 的 400 正常输入加 13 异常输入。baseline 和 candidate 是故意选择的相同 native artifact，因此 evaluator 的 `outcome` 为 `unchanged`。这验证正确性，不提出速度提升或压缩结论。`planned_workload_complete`、`report_complete`、`termination_confirmed` 均为 true，`adopted` 为 false。候选 400 次 scalar call 的累计计时 859,627 ns 包含 ctypes FFI；它不是整模型吞吐量。

| 对象 | SHA-256 |
|---|---|
| HIA source | `08593671658b43453092471a46594f56ef879b52e676017afb27ba5193a532ef` |
| canonical Core | `2174f53cdd6086398f6e9c6ab2503dcbe276dedb34db870486cf8238a5ca4925` |
| shared ELF | `0b56a2672b3a5a919820c863baeb8d9193416ab4a68b9951c127c56740ce1999` |
| 正确的精确整数 workload | `af6b2177b5d0880750f29403de85a7977767e16722ebfe08e1adb76794755a3e` |
| evaluation receipt | `24110ad474cee7ad3b860d7f8f8fc65fbfb55575adeea12c19fe3dcd0650ec6b` |

原 retained evaluation receipt 及服务器引用保留在 `receipts/evaluation2.receipt.json`。`receipts/native_runs.projection.json` 是 measurement artifact 中完整 `/native_runs` 子树；前两页原始返回内容也保留。未导出的 VM 明细和全局成本账本没有被写成已有的本地完整副本。

## 程序的数学含义和计算位置

选择的是双状态三角 renewal，不是旧 QVI166 的 State400 演化。边界状态 b、ready 状态 a、控制量 c/p/f 均在 [0,1]，dt 在 [0.05,1]。每步内固定控制量：

```text
a' = 0.5*(1-a) - f*a
b' = 0.75*((3*c+9*p+4*a*f)/16-b)
lambda = 0.5+f; r = 0.75
ae = 0.5/lambda; be = (3*c+9*p+4*ae*f)/16
da = exp(-lambda*dt); db = exp(-r*dt)
I = integral(exp(-r*(dt-s))*exp(-lambda*s), s=0..dt)
g = 0.25*r*f*I; ra = (1-da)*ae; rb = (1-db)*be-g*ae
a_next = da*a+ra
b_next = db*b+g*a+rb
```

CPU 宿主 Python FP64 `math.exp` / `math.expm1` 构造上述冻结速率流系数。lambda=r 时显式用 I=db*dt；邻近共振点使用 expm1 避免直接相减。两个新状态都依赖同一个旧状态。

当前所选已安装 HIA profile 宣告 integer/bool scalar ABI，没有 native f64/exp 原语。HIA 真正执行的是以下有界整数运算，不能把宿主系数计算称为 HIA f64 编译。取 S=2^30，五个非负系数向下取整为 Q30，检查每个参数属于 [0,S]，以及 D_b+G+R_b≤S、D_a+R_a≤S，再计算：

```text
B_next = (D_b*B+G*A+R_b*S+S/2) >> 30
A_next = (D_a*A+R_a*S+S/2) >> 30
```

对有效输入，未舍入分子≤S²，加舍入量后≤2^60+2^29<2^61，因此 u64 不溢出，输出仍在 [0,S]。这是源算术语义的推导，不替代独立 Core-to-machine 证明。

同一旧 Q30 状态下，系数向下取整及输出舍入的绝对误差上界为边界 3.5/S、ready 2.5/S，另加宿主 FP64 系数计算误差。冻结控制量传播矩阵的无穷范数为 max(db+g,da)，且：

```text
db+g <= 0.25+0.75*exp(-0.75*dt)
da <= exp(-0.5*dt)
rho <= 0.9753099120283326
E_next <= rho*E+3.5/S
```

从相同初始状态出发，统一长期量化误差界约 1.3202176577477962e-7。本地 256 步实测 5.377349232560391e-9。这只约束控制量相同的单个 renewal 更新；整个稠密反馈网络、状态依赖速率和外部记忆不能直接继承该收缩结论。

413-case workload 覆盖域端点、f=0.25 及其两侧邻点、固定随机控制、64 步宿主生成的链式输入和 13 个异常输入。额外 256-step adapter 使用真实原生前态，补充独立输入样例的反馈覆盖；它仍是有限样例验证。

## 本轮实际调试：uint64 transport 精度

第一次 compact 经普通 JavaScript JSON 解析和重序列化，把两处 18446744073709551615 舍入为 18446744073709552000，超出 u64。Evaluator 在原生执行前以 `E_HIA_ARGUMENTS` 拒绝。失败 receipt 为 `receipts/evaluate.worker.json`，错误 workload 为 `workload.retained.json`；没有把它计作通过。

修复由 Python 直接 compact，再将完整 UTF-8 JSON 作为字符串保留，避免 JavaScript Number。正确文件为 `workload.exact.retained.json`。为变动后的 workload 创建新 context，重新绑定 candidate、verify、emit 和 evaluate，没有借用旧 context receipt。两次生成的 ELF 字节相同，修复后全部异常输入按预期 abort。重现脚本自动产生精确 JSON。

## 未合并 Hepta v11 路线审计

读取并校验了 `TrillionniumFoundation/Hepta` 分支 `research/hcsn-projection-v154-5177`，head `da1756d9ee9a7b60e6418c8b63ab43edc07a093d` 的九份文档、ABI 与资格测试源。九个 Git blob SHA 全部匹配；完整内容和清单在 `hepta_v11_sources.json`、`hepta_v11_source_manifest.json`。这些是未合并候选，不能当成当前 Agent 部署能力。

| 源码/文档 | 实际状态和范围 | 复用判断 |
|---|---|---|
| `docs/HIA_HCSN_NATIVE_PHASE_V1.md`，blob `c5d34d3a61c0d7ca3ed4e51d7b35f5079b5bd0b4` | SOURCE_ONLY；显式 v11 finite add/mul/div/sqrt 和既有 expm1[-2,0]，生成 92-word cache、24-word boundary pairs | 可复用缓存一次、分域非线性、固定算序；需要真实接受的 v11 build 和 native observations |
| `docs/HIA_HCSN_PROJECTION_SUBSET_V1.md`，blob `9be40bcd732f5a240e0b40cb50137b5186b757ca` | 166 原系数、State400、五种 frame；phase/gain/sigmoid/exp 等仍来自 typed host words；仅构造及局部图检查 | 可复用 typed frame、失败前不发布输出、old/new State 分离；不能将新 Q30 状态替换后声称原 QVI166 等价 |
| `docs/HIA_HCSN_FINITE_NONLINEAR_V1.md`，blob `6b86dab43deca7167b72071f13a70771ce7451c1` | 全有限 exp(-abs)、log1p[0,1]、softplus、sigmoid 的 v11 源和误差/下溢分类证明；未提供本轮观察到的 native qualification receipt | 可作为将来 native 浮点门控候选；不能继承 Q30 测试结果 |
| `docs/HIA_HCSN_FULL166_SEQUENCE_V1.md`，blob `c372aa61719e290e3abf3e9715b23c8ae95f4856` | 文档报告先前 v164 的 17-method VM suite 通过；v165 flat native compile 在 owned buffer 处 error64，零 sequence observations。当前 selfhost_elf 修正仍标 SOURCE_ONLY，新观察待做 | 保留完整原 QVI166 移植路线；旧 VM 结果及本轮 Q30 native 成功都不能转移为其当前 revision 验证 |

实际读取的 `tools/qualify_hia_hcsn_phase_fields.py` 要求原 `require_build`，完整成功必须有 1 次 compile 和 27 次 invoke。`tests/test_hia_hcsn_projection_subset.py` 明确 prepared/not run，缺 v11 必须失败。`tools/qualify_hia_hcsn_full166_sequence.py` 保留 accepted build、closed-object inspection、link receipt、linked-selfhost invoke 和前后 source custody。这些程序定义了资格流程，本身不是成功 receipt；历史 VM 通过在本轮只按文档报告引用，未独立重跑。

Full166 是原 HCSNQ001、166 binary64 参数、五个外部已归一化输入和十个 logits，不是新大规模 stem。Call/Risk 为内部 phase observation，RESET 为模型常数和 FIFO deposition，不能直接解释为 Neuron/Cell 权限或 NDU 行为。

一个具体的后续复用方向是把 renewal 积分写成 m=min(lambda,r)、d=abs(lambda-r)，非共振时 I=exp(-m*dt)*(-expm1(-d*dt))/d。由当前控制域可把指数输入保持在已有 [-2,0] scalar 范围内。真实 v11 资格取得后可实现并重验算序/误差。这是设计建议，本轮仍使用宿主 FP64 系数。

## 重现与交付边界

从仓库根目录执行：

```sh
python tools/hcsn/direct_programmed_stem_20261227/hia/renewal_reference.py \
  --output-dir research/hcsn_direct_programmed_20261227/hia
python tools/hcsn/direct_programmed_stem_20261227/hia/native_runner.py \
  --library research/hcsn_direct_programmed_20261227/hia/artifacts/renewal_q30.so \
  --output research/hcsn_direct_programmed_20261227/hia/native_feedback_validation.json
```

第二条要求 Linux x86-64。Adapter 校验 ELF SHA，无数值 fallback；正常参数先在宿主检查以免当前 Python 进程 abort，实际原生异常路径由隔离 evaluator 覆盖。Python 嵌入接口和重新通过 HIA 服务编译的流程见 `tools/hcsn/direct_programmed_stem_20261227/hia/README.md`。

已闭合：真实 source/Core/ELF、413-case 隔离行为、256 步 native feedback、Q30 范围与量化界、uint64 transport 修复、未合并 v11 身份与证据等级。仍开放：所选部署 native FP64、当前程序独立全输入 machine refinement、原 Full166 最新 selfhost_elf native qualification，以及整个大规模 stem 的 HIA 执行和基础模型能力。这些不能由有限原语测试自动推出。

本子任务只添加两个新的 hia 目录，没有修改已有模型、创建 Git commit 或采用生产 slot。目录内收据保留 opaque execution/artifact IDs 和必要身份，不包含认证凭证。`receipt_manifest.json` 给出本子任务源和证据文件的 SHA-256 与字节数，不包括派生缓存和 manifest 自身。
