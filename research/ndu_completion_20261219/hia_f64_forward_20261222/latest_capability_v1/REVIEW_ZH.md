# 当前发布 HIA binary64 能力与最小真实仿射接线：只读增补

## 1. 结论和固定范围

当前 hepta-runtime 已有可冻结复用的整数 Core binary64 算术源，不需要重新实现另一套 add/mul。当前通用 Core 仍没有 f64 类型或 float.add/float.mul opcode；浮点语义由整数程序提供。原 supplied-ELF lowering_refinement 没有因此扩大，仍是后继准入的明确缺口。

本次正常 Git 连接器读取的 main 是 Hepta `62649f3b05e84ef1309837de52958ca6df8fb923`、hepta-runtime `4e0225bf4d426743ee800189d326e4d68fed0a59`；以下源码均按固定提交读取。没有执行 H、编译器、Native、SMT、模型、资格或 Git 写入，没有改 installed/repaired tree、Final Native V3 或旧报告。固定 17a779 的先前结论仅属于该链，本件补充当前发布库。

## 2. 现成算术体的准确合同

[finite_binary64.hepta](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4e0225bf4d426743ee800189d326e4d68fed0a59/hia/native/finite_binary64.hepta) 为 28,700 B，SHA256 `9c79fd920948720c56b1f4713c17c9eb6a23ab17338ffd6394a3795ef717313b`，Git blob `e34e9967b731151d5a50be6ef31691a52e1f59d1`。同 blob 还在 `hia/runtime_support/bellman_port/worker-source/native/finite_binary64.hepta`。

[migration.json](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4e0225bf4d426743ee800189d326e4d68fed0a59/hia/native/migration.json) native_components[120] 登记 finite-input add/subtract/multiply/divide/compare、nearest-ties-even、subnormal、signed zero；同时 legacy_call_sites_replaced=false，并明确不替代一般 NaN payload 合同。登记不等于本次实际资格或全输入证明。

| 原函数 | 实际接口 |
| --- | --- |
| f0（2–91 行） | `(readbuf,mutbuf,mutbuf)->u32`，输入恰 24 B，按小端读取 operation/a/b 三个 u64；输出至少 8 B。 |
| f1/f2/f3 | 从 readbuf/从 mutbuf 读取/向 mutbuf 写入八字节 LE u64。 |
| f4 | 检查输入 exponent 不为 2047，拒绝输入 NaN/±Inf。 |
| f8/f9/f13/f14/f5 | operation 0/1/2/3/4：加、减、乘、除、比较。比较输出 u64 0=相等、1=小于、2=大于。 |
| f6/f7/f11/f12 | shift-right-jam、整数 tie-to-even 舍入、打包及下溢/溢出处理。 |

长度、operation 或 finite-input 错误返回 0xffffffff；输出容量不足返回 0xfffffffd；成功写 8 B 并返回 8。有限输入不等于有限输出：f7/f12 overflow 返回带符号 Inf；f14 非零/零返回带符号 Inf，零/零返回固定 0x7ff8000000000000；原 f0 没有事后 finite 拒绝。

纯文本结构为 15 函数、140 基本块、485 条 SSA 赋值操作，不是动态成本。存在移位、调用与循环。此次只核源码/接口，没有运行浮点边界，也没有声称逐函数全域数学证明已完成。

## 3. 现有 Native Core 入口与原 profile 的区别

[hia_native_build.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4e0225bf4d426743ee800189d326e4d68fed0a59/hia/scripts/hia_native_build.py) 已提供 `NativeBuild(hepta_root,build_root).compile(name,source_path,standalone="filter",buffer_profile="standard")`；现存 CLI 为 `--hepta --build-root --source --name --transport {filter,stdio,image} --buffer-profile`。这里只给既有接口，不提交运行请求。

该 builder 固定 Hepta `d3e2c90173cf733e42b299d0c4274df4b593a12f`、tree `8d8b0fb8d015fb7edab302498bb9ed4c74ab6f49`、B1/B2/B3 SHA `bfd603dd2b40974d2083b567b4295fb3975938da8435dd636514fc197c485de0`，不能拿原 repaired 17a779 checkout 冒充此依赖。

compile 要求三 buffer/u32 首入口且无 scalar exports，产生 flat borrowed-buffer image，再可由固定 HIA packer 生成 syscall-only filter ELF。standard 的 input/output/workspace 为 8/8/32 MiB；这是既有 profile，不是本研究已获准的新执行预算。

[固定编译器支持合同](https://github.com/TrillionniumFoundation/Hepta/blob/d3e2c90173cf733e42b299d0c4274df4b593a12f/docs/HIA_SELFHOST_CORE_SUPPORT.json) 明列 checked shift、整数 mul/div、loops、直接 calls 和 bounded buffer；容量为 128 函数、8192 指令、每函数 256 块、总 1536 块、1 MiB source。源码形状落在这些静态上限内不等于已经实际编译。

builder 将模块标为 development_fixed_point，bootstrap 还明确 matching_source_cold_qualified=false；该编译器合同的 core_admission_application.all_input_refinement_proved=false。因此编译器固定点/语义准入/有限数值对照不能替代独立机器 refinement。

## 4. 当前公开 lowering_refinement 仍不能直接覆盖它

最新 hia_schema.py、hia_opcodes.py、hia_safe_core.py 已逐字与原 repaired 来源比较，三件相同。最新公开 [catalog](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4e0225bf4d426743ee800189d326e4d68fed0a59/src/mcp/hia_tool_catalog.json) SHA `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9` 也等于既有实际事务绑定值。

[hia_safe_core.py](https://github.com/TrillionniumFoundation/Hepta/blob/62649f3b05e84ef1309837de52958ca6df8fb923/hepta/hia_safe_core.py) 66–84 行：

| Profile | 真实限制 | 直接冲突 |
| --- | --- | --- |
| 单函数 SafeCore | 1 函数/16 块/64 操作/最多 1 borrowed range，无 CFG 环 | 原库 15 函数、140 块、485 SSA 操作、三 buffer 及循环。 |
| scalar-call | 最多 4 函数/总 64 源操作，每函数单块，无 borrowed memory | 原库不是这种无环纯标量调用 DAG。 |
| 操作集合 | add/sub/mul、bitwise、compare/select；没有 shift/div/rem | 加、乘本身也依赖 checked shl/shr，不是只删除除法便能进入子集。 |

[discovery](https://github.com/TrillionniumFoundation/Hepta/blob/62649f3b05e84ef1309837de52958ca6df8fb923/hepta/hia_safe_core_discovery.py) 区分 library checker 与真正签发的 Agent profile；签发后可以通过 verify/evaluate/adopt 消费，但仍不改变上述有限范围。不能把默认 discovery false 写成所有已签发 profile 均不可用，也不能把它变成该软件浮点库的证明。

本次没有发现覆盖该库的更宽 supplied-ELF 证明 profile。原 lowering_refinement 必须保留；当前三 buffer NativeBuild 路线不是原 u64 scalar 事务 ABI 的原位替换，不能通过删证明要求或改目标来声称完成。

## 5. 最新发布的资格引用尚缺完整来源

[hia_native_bellman_qualification.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4e0225bf4d426743ee800189d326e4d68fed0a59/hia/scripts/hia_native_bellman_qualification.py) 明定每操作 33162、总 165810 算术案例和 7 个参数对照，核完整 input/native/reference 字节及 manifest/原进程收据。这些只是此处读取的预期常量，没有被当作本次通过结果。

完整 hia Git 子树 5184 条、truncated=false；下列被它明确引用的路径均不在该固定树：

- `hia/native/bellman_core_component.json`
- `hia/native/bellman_core_abi.md`
- `hia/tests/hia_native/test_finite_binary64.py`
- `hia/tests/hia_native/bellman/qualify_binary64.py`
- `hia/tests/hia_native/bellman/qualify_bellman.py`
- `hia/tests/hia_native/bellman/qualify_signed_zero.py`
- `hia/tests/hia_native/bellman/make_bellman_oracle.py`

前两路径固定提交读取亦失败。只说明当前发布树缺少这些引用，不推断其他未读归档从未保存。该 qualifier 的 source_evidence() 先读 component，所以当前 checkout 不能直接重建其完整旧资格。原 165810 域需要取得实际原件和完整驱动才能复用为可核事实。

[现存 build driver](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4e0225bf4d426743ee800189d326e4d68fed0a59/hia/scripts/hia_native_bellman_build.py) 确有编译 finite_binary64 的调用，但也依赖外部 drivers，且生产替代标志保持 false。其他更大 Bellman port 镜像及其历史资格不自动证明本算术模块或原机器 refinement。

## 6. 32×128 encoder.0 的最小接线方案

以下是 SOURCE ONLY 方案，尚未写新执行器、读取数组或形成请求。保留原 finite_binary64 和现有 64/96 字事务；新模块仅增加一个固定维度入口，机械保留原 f1–f14 算术 helper 原文。不增加 opcode、解释器、Python 数值 fallback 或 owner。

真实父模型为完整 21-role/119864 B 快照；encoder_0.bias=[6424,6680)，shape32；encoder_0.weight=[6680,39448)，shape32×128。这来自原已核完整布局，不是另造数组。其余模型角色继续完整 SHA 绑定。

| 新入口固定区段 | 字节/语义 |
| --- | --- |
| readbuf [0,119864) | 原完整模型 snapshot，Host 先核全21角色与完整 SHA。 |
| readbuf [119864,120888) | 一个预先固定的真实输入行，128个LE binary64，共1024B；当前尚未提取并形成该行 SHA，必须在执行前绑定。 |
| mutbuf output [0,256) | 32个结果字；成功一次发布。 |
| mutbuf workspace [0,256) | 暂存32结果；输入/output/workspace依原借用ABI保持所需互不别名。 |

入口先核 input恰120888B、output/workspace各至少256B。以固定 j=0..31、k=0..127 顺序，用 f1 读取真实权重/输入字，用 f4 拒绝不有限输入；每行 acc=+0，逐次 f13(weight,x) 后 f8(acc,product)，最后 f8(acc,bias)。每个中间结果继续 f4 检查，任意失败只允许 private workspace 已变化，output 未发布；32行全部成功后再复制256B到 output，返回256。错误码须在新小入口协议中显式固定，不能冒称沿用原24B算术入口全部状态。

成功路径恰4096 multiply、4096 accumulation add、32 bias add，即8224个顶层算术 helper 调用；registered Linear MAC 为4096，bias32另列。源码操作数、helper内部循环、实际 Native CPU/墙钟、编译/SMT/初始化都需独立登记，不能把4096 MAC解释为机器指令数或提速。

这是明确的逐乘舍入、逐加舍入 RN-even 参照，不是 FMA；PyTorch/BLAS 的具体累加次序可能不同，不能宣称逐字等价，也不含 tanh/第二层/softmax/q+。若要对原模型输出给数值等价或误差保证，仍需原实际数值合同和有依据的对照。

原模型来源为 `/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-v2/frozen_v2/source/references/model.py`，9383B，SHA `a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891`。完整父 snapshot 为原 HIA96 run 的 `transaction/state/artifacts/116d4a470398ca3fe540b04e837f7ca1aa7d4a4d4f61c955bcc0424e8e85aaf8`。这些旧真实身份不赋予新 forward 执行/采用权限。

## 7. 当前缺口与下一步界限

可直接复用的实质内容是原算术算法、已有 NativeBuild/三 buffer ABI，以及真实21角色布局。仍缺：新输入行1024B的固定身份；当前 qualifier 所引用的完整来源/实际数值证据；对新算术/循环/缓冲区程序适用的独立机器证明与同一实际 artifact 的 receipt。第一层仿射即使有限对照通过，也不能自动关闭最后一项，更不能代表四模态或全局NDU。

本报告与 SOURCE_BINDINGS.json 只记录可复用路径和缺口，不改原 lowering_refinement，不复制大算术实现，不新增 owner/runner/资格框架。Root 决定下一步实际派发；本代理没有待回收的执行任务。
