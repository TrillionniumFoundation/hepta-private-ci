# 同一 HIA ELF 接入真实 FIT64 owner：Root 复核

## 已完成的接合

同一 30,152 字节 HIA ELF 与已接受的 25,632 字节更新后参数已进入原 FIT64 owner 的实际 query 边界。
本次真实执行 112 次 native 调用、128 次 task HEAD、0 次 Python critic HEAD；896 是沿用原注册预算的逻辑 HEAD 等价量。
四个原生分数和选择器均从实际调用返回，112 次返回分别进入 112 个实际选择事件，无 oracle selection 或恢复旧状态替代执行。

400 个 reached nodes 的 6,800 个完整 operational 字段、64 个世界的路径、输出、费用、风险与父原件相同。
原 owner primitives 保留 848 transitions、224 selectors。
原 NDU evaluator 实际执行 336 个 flow、16,128 个 Taylor 项，199,836 字节 NDU_EVALUATION.json 与父原文逐字相同。
根值区间为：

\[
[-26542718995022976219458904749/2^{97},
 -53085437990045952438917809455/2^{98}].
\]

两项风险均为 0，平均 terminal utility 为 -853/8192。真实 NDU 相等来自相同条件律、路径、输出和费用，以及实际 evaluator 接合；不以区间重叠替代等值证明。

## 保留的首次失败与最小修复

v1 原 H 1a2b9f90d32-49c7-1c5e 返回 exit1：
新增比较门直接比较 Python tuple 状态与 JSON list 状态，报 same operational node field 0/state。
该次已完成全部112次native调用，但尚未运行 NDU 或 after 快照，不能算 owner 成功。

完整 v1 源和13份原输出均已保留。修复只把新增门改为字段存在性加完整 io.raw_json 等值；
未删字段、加容差或改变状态、参数、选择、时钟和费用。v2 用独立 namespace，材料化前后保护旧16源+13失败输出等62原件。
v1和v2的 LIFECYCLE.json 及 NATIVE_RESULT.json 实际全字节相同，表明修复的是观察表示。

## 实际进程

| 阶段 | Job | 终态 |
|---|---|---|
| v1 owner | 1a2b9f90d32-49c7-1c5e | H1，完整失败原件 |
| v2 materialize | 1a2b9ff2c75-49c7-1ce1 | H0，全双流 |
| v2 owner | 1a2ba019e63-49c7-1d4e | H0，full/durable/双 EOF |

v2 沿用60秒材料化、180秒owner外帽；owner为1 GiB、CPU100%、nice15，原CPU和内部工作上限未扩大。
输出共13份、848,552字节；227条native journal记录完整落盘。77个runtime文件、99个module、15源与21输入首末一致；
原43个 selector 环境值保持 null。原 maps 原始地址文本摘要可变化，已加载文件、模块及内容身份一致。
实际耗时只作为本次记录，不构成性能优势结论。

## Root 独立检查

Root 未运行新 target 或 Reader，完成9,153项独立检查：

- 全部源/失败/实际成员 pins，原始 H 请求/start/宽整数fingerprint、完整终态和连续 hex 双流。
- 最小 source delta、冻结源与实际 argv、材料化真实文件和旧文件保护。
- 112个实际输入行逐字节 pin 接已通过的240行资格包；448个 signed score与112 selector从原生返回 bytes 独立解码。
- 所有实际 query 和 choice call index 各覆盖112次，逐项接合原 Reader 和 owner。
- 400节点完整字段、全部世界路径、原 NDU 文本、费用和风险接合。

reached native 最小 margin 为3037 Q24单位；全240资格集的最小值仍为2074，二者范围不同。
无新 fit、encoder、参数候选、ELF重发或重新链接。ranking logits 仍不是校准的 NDU 值。

## 原件和适用范围

| 包 | Git blob | 原始字节 |
|---|---|---:|
| 首次源 | e039de399acb6d2b7b914d8887909fb5e697e65a | 928882 |
| 首次失败 | 28ca980b97035b2b24c065ac83ae41fb6a3bf009 | 1930746 |
| 最小修正版源 | dbe7c159ec6df212d987a01db4c8b134f4cc4904 | 839563 |
| 修正版实际 | f01b398e19b3099eb8310f11b9606f54a87d78e4 | 2669232 |

UTF8 envelope 保存各完整原文本；原字节和SHA256在每个 envelope 内。父 guarded owner 原件也完整保留，方便独立复核。
这是限定 FIT64、同一ELF/参数、同一离散注册law和费用下的实际 owner接合。
Rust Cell 部署、自然四模态生成、通用 HIA 后端 refinement、真实成本/延时优势尚未由此证明。
后续短三臂基准分别比较原 Reader、同一 fused 算术的 Python 和同一 HIA ELF，以区分算法化简与原生执行贡献。
