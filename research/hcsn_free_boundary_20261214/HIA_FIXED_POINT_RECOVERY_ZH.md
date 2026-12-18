# HIA 固定点原型：原请求恢复记录

本轮恢复了原 HIA 描述请求及三份 retained contract 的实际字节，并逐项验证 SHA-256。**没有创建 context、导入 candidate、发射原生代码、evaluate 或 adopt。**

## 已恢复证据

通过官方异步只读 `operation_start(process_read)` / `operation_result`，取回原 manifest、backend、examples 描述请求的完整 stdout。三个流均到 EOF，stderr 为 0 字节。随后使用它们明确返回的 artifact URI 读取正文。

| retained 正文 | SHA-256 |
|---|---|
| manifest | `d05cf5c78bed8da1cb9486f307097e4a2303780dd76da1c7ee44bafbee08969c` |
| backend | `8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee` |
| examples | `0e473d21aecff3eebb9760cd10debff8d3894014db379e2d85281d53a5ea33e9` |

正文原样保存为 `hia_contract_*_v1.json`，没有附加换行。两个阶段的实际 worker stdout 保存在 `hia_describe_*.stdout.jsonl` 与 `hia_read_*.stdout.jsonl`。文件 hash、六份 SDK payload 的完整性检查和原请求身份见 `hia_fixed_point_recovery_v1.json`。

曾按先前摘要把 backend/examples 的 status 查询发往 rog；服务器拒绝并指出实际归属 x230。随后只读恢复原 job，没有再提交描述或编译效果请求。该纠正保留在 receipt 中。这些是指定版本的 retained contract，不代表项目所有后端的现状。

## typed API 仍为 unknown

三个 `hia_read` 均报：

- `HIA_OBSERVATION_UNAVAILABLE`；
- phase `runtime_observation`；
- stage `final_publication`；
- cause `publication_changed`；
- typed status `unknown`，仅允许观察原请求。

| 正文 | 原 job | 请求 SHA-256 |
|---|---|---|
| manifest | `1a2733e85e4-10ced-16db1` | `7a4a28255811701bc624bd3571bbfcd89d979b415f13d004c83b116ac9b6d6ab` |
| backend | `1a2733e85e4-10ced-16db0` | `0a8db84fa651930337917ce9a08fb74bd0f4aaecce67cd9b434597cf579e6964` |
| examples | `1a2733e86f4-10ced-16db2` | `a17cd4579c5f23f019c51535843bcd99574901baa00d1f25488e3c0a6a7f60b1` |

保存的 worker stdout 写有 `complete: true` 和 response `completed`。异步恢复与 digest 校验确认这些字节可取回，**没有把 typed API 的 unknown 升格为最终认证成功**。本轮到此停止 HIA 操作，不循环重试或进入原生 mutation。

准确状态是：契约正文已恢复；typed 最终观察受阻；HIA 原生资格未执行。阻塞属于输出发布/观察协议，不是 Q31 数学失败，也不是此前的云端 keyring 锁。

## 已选 backend 的明确范围

以下只依据本轮恢复的 `hia-backend-v1`：

| 项目 | 契约 |
|---|---|
| 目标 | `x86_64-unknown-linux-gnu`；direct profile `hepta.hia.program.direct-linux-x86_64.v1` |
| Core schema | v1 至 v8；列出语言版本不等于普遍原生精化证明 |
| ABI | integer/bool scalar 输入；至多一个 scalar/unit 返回值 |
| 整数 | checked/wrapping 加减乘；checked 除、余数、移位、取负；类型转换、比较、位运算、select |
| 导出/栈帧 | 最多 128 个导出，最大栈帧 65,536 字节 |
| 生成/链接 | object 不使用外部汇编器；shared 链接器单独标识为 GNU ld |
| 资源 | disposable child 的墙钟/CPU/地址空间限制；不承诺 VM tick 上界 |
| 精化 | `universal_backend_refinement_proved: false` |
| self hosted | 本 profile 为 false，不能据此否定其他 profile |

其已列 opcode 没有浮点 exp/erf、矩阵乘法、自动微分或 GPU 算子。因此该 profile 不能直接承担现有 FP64 PyTorch 金融计算图与端到端 BP；不能将此描述为 HIA 永久不可能支持这些功能。

## 与 Q31 原型的对应

`fixed_point_contact.py` 给出固定中心参数的三组 17 项系数，输入为 `t=x/0.08` 的 Q31 编码，`Q=2^31`。参考乘法舍入为 `sign(a*t_q) * ((abs(a*t_q)+Q/2)//Q)`，即最近舍入、半值远离零。不能直接替换为向零截断或带符号移位。

既有整数证书对所有 `|t_q|<=Q` 以系数绝对值之和控制 Horner 状态，证明乘积加舍入偏置不溢出 i64。约 7.71e-9 的误差界只相对于这些固定 FP64 系数定义的多项式，不覆盖金融定价、Taylor 截断和浮点系数生成误差。

整数乘、符号处理、除法、加法与条件选择提供了潜在实现路径。单结果 ABI 可采用独立导出分别返回通道。这里仅列需求，不是已生成 HIA 源码：精确 grammar、Core 类型/常量表示、opcode 语义和 validation 正文仍未读取，不能凭操作名称拼造方言。

量化函数是离散函数；共享接触常数和一阶系数不会使其成为可用于普通 BP 的 C1 映射。固定点标量证书也不能证明完整网络轨迹或 FP32/Q31 稳定性，尤其不能直接覆盖小 Risk 差值再经大读出放大的权重编程回忆网络。

后续须固定 source/opcode/validation contract，冻结 workload/objective/cost-policy，取得 context/admission/encoding/refinement 范围内的实际回执，再做整数参考对照。外部模型、工具和构建成本未知时应为 null/incomplete，不可视作零。本轮没有 HIA 推理或训练加速数字。
