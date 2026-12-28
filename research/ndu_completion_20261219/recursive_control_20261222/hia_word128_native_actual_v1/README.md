# HIA word128：原生算术资格与原件完整性

**已确认固定 556 次 HIA ELF 调用的算术、状态和缓冲区结果。原记录有两处 64 位任务指纹精度损失，完整元数据一致性检查保留失败。**

Root 用保留的原始字节独立进行了 4,885 项核对：4,883 项通过，两项失败均为前置确认中 request_fingerprint 与原始 H_START 不同。ROOT_REVIEW.json 保持 passed=false，同时明确 native_arithmetic_and_recorded_stage_contract=true、complete_metadata_fidelity=false。

## 实际结果

- 528 次算术调用：465 次成功、63 次预期 u128 溢出；另有 28 次入口拒绝。
- 完整调用目录、顺序、原始输入、状态、商/余数和 canary 已核对。
- 公开商和余数均为八个 16-bit limb，成功商最大为 2^128−1。
- 63 次溢出修改 scratch，但公开结果区未提交；28 次入口拒绝全缓冲区不变。
- 原 GNU ld 链接的 ELF 为 34,208 字节，SHA256 为 4ee079485cc5a153ab6d4290c46c4d485ba003b299ba40821f4773e66ac54e32。
- 原执行共一次加载、556 次调用。Root 复核没有新增 H、编译、模型或原生调用。

## 两处保留的真实缺陷

| 原任务 | 原始精确指纹 | 前置确认中的值 |
| --- | --- | --- |
| materialize / 1a2bac43501-49c7-3745 | 8946927047814871694 | 8946927047814872000 |
| emit / 1a2bac7fec4-49c7-37b6 | 15357734220822766618 | 15357734220822768000 |

已定位为 caller 的 JSON.parse / Number 转换。原始 H_START 文本保存精确值，job_id、完整 request_digest、终态、源码与产物摘要仍一致。原 frozen stage admission 以这些身份字段和完整结果/双流为条件，并未使用该数值 fingerprint 作判断。

原件全部保留；后继 caller 改为无损整数解析，禁止把已舍入 Number 转字符串当成修复。该后继修正不反向修改原件，也不需要重跑已核对的算术。METADATA_DEFECTS.json 精确保留差异，ROOT_REVIEW_REVISION.json 区分检查器 cwd 预期修正和真实数据缺陷。

## 原件与复核

ACTUAL 五片按 TRANSPORT.json 顺序拼接；SOURCE 两片按 SOURCE_TRANSPORT.json 顺序拼接。分别恢复原始 127 成员实际包与 33 成员源码包，总字节数和 SHA256 已核对。全部 H start/status/read、完整双流、20 个 emit 与 12 个 native 产物及文件运输原回包均在实际包内。

ROOT_VERIFY_BODY.js 是独立 BigInt 原字节检查器。HELPERS_BODY.js 提供 UTF-8、SHA256 与无损 JSON。REVIEW_COMMAND.cjs 读取保留数据，不加载 ELF；它对完整记录检查返回非零退出码，因为两处原始精度缺陷仍存在。原始检查器和首次结果同时保留。

当前资格是有限原语的真实执行证据及对应源算术不变量。Riccati flow/指数的原生组合正在接续；本目录不声称该组合已经执行，也不把旧 181 SMT 或 539 主机参考当作本循环 Core 的通用后端证明。
