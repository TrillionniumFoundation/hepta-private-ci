# A4b Stage 2a：完整来源材料与纯输入身份

本阶段交付 A2 的 pure inspect_inputs/borrowed_inputs，以及独立 temporal crate 的完整 frozen material codec。它没有 typed attempt journal、live permit 或 completion；这些仍由后续 Stage2b/3 接入。

产品依据已封存 Stage1（发布提交 af7cf38b8856bb5f28ee0daab0b6cc4aa3efe225）；执行前合同 0a2dfd1d422bca5501b059b6b3680118d16cd133 保持不变。A2 的实际 propose 实现与旧父blob的对应尾段逐字相同，不以新接口宣称数值算法改善。

## 行为

ScalarCreditUpdatePortV1::inspect_inputs 复用原 new 的 source/row identity 检查，只返回 dataset/profile/byte bound 信息；new 调用同一函数。borrowed_inputs 只借出原不可变输入。两者不执行 credit，不赋予来源、模型更新或发布权限。

FrozenScalarCreditMaterialV1::from_current 经真实 A3 artifact/bundle owner、CURRENT 重验及同一实际 payload，再从 A2 port 冻结完整 HEPTACH1 bytes、source receipt、request、contract、单坐标和全部 rows。请求标识与预算由调用者给出，其余字段来自实际 port。来源读取/预处理权限必须已由宿主持有。

material.validate 用同一个 inspect_inputs 核 dataset/profile，并单独核 A2 的 request/scope/base/frontier/generation/mask/budget 早检条件。cold from_bytes 不构造 learner，不调用 credit，不生成 candidate。它只恢复历史数据；旧 manifest/receipt 不是当前授权。

材料 wire 域为 hepta.scalar-credit.material.v1，canonical JSON 必须完整回编码等值。保留 registry、bundle owner、声明 cell frontier 及 payload/semantic-head 各自身份，禁止把它们当同一个摘要。读取上限 1 MiB，HEPTACH1 16 KiB，rows 1..64；数值 kernel 预算之外的解析/owner/I/O成本仍需host单独约束。

## 实际验证

| 执行 | 结果 | ROG job |
|---|---|---|
| material_round1 | 3 passed，首次成功 | 1a296900ad8-d253-1f01 |
| a2_compat_round1 | 原 A2/A1/outer 17 passed，首次成功 | 1a29691a1a4-d253-1f2b |

三项材料测试实际发布并回读受控工件、append bundle、重验CURRENT，再执行原对象canonical roundtrip以及request/row身份不一致拒绝。它们没有调用 propose。A2回归测试是另外一次执行，包含其原有实际credit与candidate路径；不能把它的调用次数写成材料路径调用次数。

原 A3 source_fixture.rs 经同一精确源文件复用，只有测试用 V2→stable projection 在本 crate 有一份字节相同的 private函数。没有复制生产owner。fixture的确定性签名身份仅用于本地受控资格，未使用用户凭据。受控rows不声称获得真实用户轨迹或生产Memory权限。

313项输入的完整来源、两组stdout/stderr/result、原/新A2源差异和锁文件均保留。新增研究manifest没有改变产品Cargo依赖；所有既有外部package version/source/checksum一致。两次测试首轮均成功。原目录的封存 job 1a29695cd69-d253-1f78 返回 launch_unknown，status 找不到 job 目录，system/user unit 均 not_found，cancel 仍未确认终止；它不能算成功收据。未重复该不确定任务，而是从严格匹配测试 manifest 的源建立独立 sealed 目录，单独执行格式化/封存。原测试目录不改写，完整观察另存 UNCERTAIN_SEAL_RECORD。

最后 scoped just fmt 后未重跑测试；实际测试输入与最终格式化pins分开保留。A3测试临时工件随fixture释放，当前证据是完整原始运行日志、源码断言及来源pins，不能称这些临时二进制已另行归档。Stage3将另行保留真正typed journal和canonical材料。

## 保留边界

本阶段只证明 typed材料与身份接口的正常功能接线。真实生产rows admission、typed durable attempt、candidate发布、EVAL/selection/adoption和RSI均未由本阶段闭合。解码历史材料不授予再次计算或恢复原许可。
