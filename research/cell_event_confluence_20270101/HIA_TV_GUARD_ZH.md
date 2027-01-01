# 缺失证据 TV 预算：已执行的 HIA 整数核

日期：2027-01-01。此目录把 `THEORY_ZH.md` 的概率误差界落实成一个有明确整数合同的 HIA 检查函数。来源、模型和 likelihood 范围由原证据 owner 提供；函数负责核对给定误差预算的算术关系。

## 1. 冻结合同与证明

入口为 `tv_bound_q24_ok(m:u64, upper:u64, d:u64) -> bool`，空 effects、无借用缓冲区、无除法、无外部调用。令 Q=2^24，合法域为

\[
1\le m\le M\le4095,\qquad 0\le d\le Q.
\]

在合法域内返回

\[
m(Q+d)^2\ge M(Q-d)^2.
\]

两边非负，取平方根并移项可得等价条件

\[
\frac dQ\ge \frac{\sqrt M-\sqrt m}{\sqrt M+\sqrt m}.
\]

因此 accepted 表示拟采用的 Q24 数值是给定区间所蕴含的保守 TV 上界。likelihood 可用共同正比例缩放表示为这个整数区间，后验和范围比不变；将实际实数区间映射到整数时须保守取界，不能把未知范围或向内舍入当作有效输入。

最大左侧是 `4095 * (2Q)^2 = 2^62 - 2^50`，右侧小于 2^60，合法域内 u64 不溢出。源码使用显式 wrapping 算术；非法原始输入的范围谓词为 false，纯模运算完成后最终布尔合取仍返回 false。这依赖原始 u64 的 unsigned 比较语义，不依赖任何 signed cast。

`m=M=1,d=2^63` 是重要拒绝例：如果错误地把范围比较 lowering 成 signed 比较，就可能错误接受。v2 工作负载包括该例、2^64−1 和其它高位输入；完整 JSON 作为 UTF-8 artifact 传递，未通过 JavaScript Number 重编码其整数。

## 2. 本轮实际执行

- 源码：`hia_tv_guard.hepta`，SHA-256 `2678051e42a9b4eda56a185676fa71321a2c349fd410fb480261cf269a03d401`。
- Core：`bf11ce65f5e17fbbc2a875bd57becd60aa9b3140de13a69f7df4f4389028f1ad`。
- Object：`8459913d33e475a7a9fab3eddf47d03787aa1cad28a86ff35851063e1ab21b81`。
- 最终 ELF：`9e4afd569b83ed5ae40d3e8e780655699f6805cd2c792113e494577104632bf5`，13,720 字节。
- HeptaRuntime 的实际 HIA MCP 在 x230 完成 source retention、context、完整 Core admission、直接机器码生成、最终 artifact 检查和原生执行。使用 hosted Python frontend/compiler owner、HIA direct backend 和独立 linker；没有 LLVM codegen 或外部 assembler。

独立 supplied-ELF profile 是 `hia.agent.safe-core.scalar-supplied-elf.x86_64.v1`。Z3 4.15.4 的五个义务给出：调用合同非空 SAT；内存边界、SysV 保存状态与栈对齐、全输入模型终止、Core 与最终机器码的 return/abort 关系四项 UNSAT。检查实际保留的 Core/object/ELF，不以重新生成同样 bytes 代替语义检查。独立模型统计为 112 条解码指令、110 个符号步骤、最大模型栈 312 字节。

这是该单函数、指定 x86-64/ABI/loader 假设下的全输入模型结果。完整 ISA、Python 检查器自身正确性、整个 HIA 语言及现实调用栈有效性仍是各自独立的边界，详见 `HIA_RUNTIME_RESULT.json` 的原始 flags。

有限工作负载由 `qualify_tv_guard.py` 冻结：79 个合法 likelihood 区间的边界及拒绝输入，共 408 个不同 case；与 90 位 Decimal 根式和精确整数二分对照。另有 10,000 个随机 u64 非法输入的 Python wrap 对照，这部分不计入原生 case 数。

完整原始 measurement（1,529,298 字节）已按保留摘要取回；baseline 与 candidate 各完成 408 次、合计 816 次原生调用，两栏均零 mismatch、退出 0、确认终止。不同输入仍为 408 个。同一原生 artifact 被放在 baseline/candidate 两栏执行，以验收固定行为；evaluation outcome 是 `unchanged`，没有优化收益结论，也未执行 production adoption。最初保留的 v1 有 401 case，新增七个高位输入后冻结 v2；v1 未计作另一轮科学或原生实验。

## 3. Colab 重现与后续接线

优先使用 HeptaRuntime 分配的 Colab CPU 执行 `qualify.py`、`independent_audit.py` 和 `qualify_tv_guard.py`。三个阶段 exit 0，六个预期 artifact 全数回收；四份科学 JSON 与本地逐字相同。原资源已释放，只有一次 runtime/kernel 提交。具体版本、时长、身份见 `COLAB_RESULT.json`。这次 Colab 重跑的是数学 reference，HIA 原生执行在 x230。

原生实现与数学 reference 目前处于独立资格层。将此 guard 接入 VERIFY/LEARN 前，还需由原 owner 绑定模型、来源、时间窗、共同缩放和实际区间；实际状态响应系数 beta 与网络比较增益 q 也要来自对应 kernel。返回 true 不会创建来源事实、关闭缺失数据问题或赋予修改 live state 的权限。

## 4. 复现文件

```sh
python3 -B qualify.py --out RESULT.json
python3 -B independent_audit.py --source qualify.py --out INDEPENDENT_AUDIT.json
python3 -B qualify_tv_guard.py --out-dir .
```

HIA 复现使用实际安装的 MCP discovery profile，按 `HIA_RUNTIME_RESULT.json` 的 source/workload 身份重新执行 import、core admission、shared emission、encoding check、independent supplied-ELF validation 和 workload evaluation。不要把旧 context、artifact 或 generation 当作新安装的权限；本轮完整操作原件、保留 object/ELF 与测试记录随审计证据包提供。
