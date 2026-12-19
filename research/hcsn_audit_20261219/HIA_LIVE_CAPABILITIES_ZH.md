# HIA 当前服务能力：本轮实时只读核对
日期：2026-12-19。补充仓内历史执行证据；没有编译、原生执行或采用新候选。

当前 catalog SHA256 为 \`61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8\`，backend profile 为 \`hepta.hia.program.direct-linux-x86_64.v1\`。已成功读到的后端契约为：

- target：x86_64-unknown-linux-gnu。
- 外部 ABI：integer/bool scalar inputs，最多一个 scalar/unit result。
- 支持整数算术、比较、bit、borrow/buffer/chain/call 等原语；这一清单没有浮点、exp、erf/CDF 或 GPU 原语。
- 对象生成不使用外部工具；shared linker 使用 GNU ld。
- 这一 profile 的 self_hosted=false、universal_backend_refinement_proved=false。

这是当前已发现服务 profile 的范围，不是对整个 Hepta/HeptaRuntime 所有分支或其他后端的否定。

manifest 与 backend 的内容身份分别为：
\`d05cf5c78bed8da1cb9486f307097e4a2303780dd76da1c7ee44bafbee08969c\`、
\`8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee\`。
v8 language catalog 内容读取返回既有操作尚无确认终态的 unknown；未分配替代请求，未用它推断全部语言语义。

## 对 HCSN 的实际工程要求

已有 Q31 标量 MAC 与状态 VJP 是真实起点。完整训练步还需要：

1. 批量输入/输出及 active density、refractory queue、边界和梯度的状态 ABI。
2. 正态密度/CDF、指数、开方和稳定尾部式，或有明确误差预算的定点近似。
3. 共享核/输运/renewal 循环与内存布局，减少逐标量跨接口成本。
4. 完整物理参数、反馈及 reset-source VJP，覆盖实际 warm state。
5. 整个 forward/backward/update 的时间、内存、质量与失败成本测量。

内部 buffer 原语存在，不等于外部批量张量 ABI 已成立；源语言表达能力、原生 target、调用接口和数值资格须分别核对。HIA 的工程优化不自动补足标签目标的可识别性或泛化。

公开 profile 原文与读取身份见 [HIA_LIVE_CAPABILITIES_20261219.json](HIA_LIVE_CAPABILITIES_20261219.json)。未知 catalog 读取只记录状态与范围，不发布内部 host/job 标识。
