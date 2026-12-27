# HIA K256 固定神经算子：完整 181 项证明运行

## 已接受的结果

实际 H：x230 / `1a2b89adc9d-49c7-5e1`。
request digest：`9de0045ad21a77644c83b629aff502de318f8c4cf2084e4b5e14cb5fffd43d0b`。
H0、完整持久双流、terminal 已确认；stdout 502 B、stderr 0 B。
Root 对所有原产物独立执行 2113 项内容与身份接合，全部通过；没有新增一次 solver 调用。

| 项目 | 实际结果 |
| --- | --- |
| 查询 | 181；1 个预期 SAT、180 个 UNSAT、0 个 UNKNOWN |
| 前四项 | caller 非空、内存边界、SysV、模型终止；全部保留 |
| 最终组合 | 3 项结构义务 + 6 × 29 = 174 个终端组合 |
| 删除的组合 / 新增前提 | 0 / 0 |
| 原始公式保全 | 前次全部 171 个公式逐字一致；本次补完余下 10 个 |
| 等价改写 | 74 个查询、80 处完整析取改写、4 条记录；107 个查询未改 |
| 原共享预算 | 60000 ms；实际完整验证 21.839850605931133 s |
| 求解累计时间 | 18.55884346179664 s；不表示模型推理性能 |
| 原始输出 | 365 件、1899034 B；加三份 H 响应与 agent 审阅共369件 |
| 源码与环境 | 58 源文件、3 runtime 文件、3 原始被证对象首末一致 |

完整原件及索引已发布于提交 `87340d5ad9c0be4a3d90f7538a65897ca6f96572`。
原 immutable 包 `e0ccfc348bfa41e1c566f4bf584a50562c3a44c3` 为 2512929 B，SHA256 `1f0c27cc1d87e359dab34dcae8ab7460697f37ddbc41e550477ee5935d81df28`。

## 本次闭合的具体障碍

此前同一被证对象在 60 秒共享预算内仅到第171项，完整 refinement 尚未成立。
本次保持 Core、object、final ELF 和原先模型、ABI、借用条件，先经独立引理核验，再对完整 split-carry 析取做无条件等价改写。
原公式全文以注释保留，实际送解公式另有 pin；Root 重建每个原公式，并与前次原字对比。
第一至第四公式不改，全部终端路径先完整生成，再做末级查询改写。原60秒预算没有延长。
因此该固定对象的完整模型内 Core→final-image refinement 障碍已闭合。

## 证明范围

结论针对固定 `k256_j` 神经定点算子的返回、abort、调用者内存字节、内存边界及 SysV 保持。
Core SHA256 为 `c5b74afd73dc375f3e502e786ca9dd0680eb89f222e10cb71eb69ccffa0f1539`；object 为 `051dd27c3f86ace5781fd8f27e9ef114f557ff37fea80a628cf8603fab323c13`；ELF 为 `907ac8c2e1d7fbd1faf169814cf6e87ffcab82344374e8b8ef14a7285727a2dc`。
本次没有执行目标 ELF。实际 Python Core/x86/ELF 模型与固定 Z3 实现仍是受信基础；完整硬件 ISA、整个 HIA 语言及 checker 自身 soundness 未在此证明。
调用者分配/栈有效性、loader/abort 绑定仍按原假设；并发、信号、硬件故障、时序与侧信道不在该合同内。
这个结果也不等于真实全模态训练收益、decoder 完整性或生产推理已完成。

## 可复核文件

ROOT_ACCEPTANCE.json 保存独立汇总和原假设；ROOT_CHECKS.jsonl 每行容纳最多25项检查，合计2113项。
ROOT_RETAINED_VERIFIER.js 的 verify(c,h) 输入固定原件映射、原完整包文本、执行 companion、旧失败原件、材料化及引理 bootstrap。
ROOT_VERIFIER_HELPERS.js 作为函数体返回 h；只提供字节、hash、保留宽整数的 JSON 解析与结构比较。
原件的 content 字符串逐字保存，包括大于53位的十进制整数；辅助解析仅把宽整数转成十进制字符串用于比较，不重写原件。
复核器开发时修正了一处范围接合：引理阶段不读取 Core/object/ELF，实际对象应与前次 artifact 及本次首末比较；该修正未重新运行证明或改变任何产物。
