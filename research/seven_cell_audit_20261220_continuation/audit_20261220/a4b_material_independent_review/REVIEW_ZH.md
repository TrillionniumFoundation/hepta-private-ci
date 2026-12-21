# A4b Stage 2a：完整材料与纯输入检查的独立复核

日期：2026-12-20。**PASS_LIMITED_MATERIAL_QUALIFICATION。** 固定对象内未发现需要阻断此材料切片的功能错误。它闭合完整来源材料的冻结、历史数据往返和 A2 输入身份抽取；typed journal、两类 authority observation、live permit、原 attempt/completion 持久化仍属于后续阶段。

本次没有重跑作者测试、credit、拟合或 native。独立 retained-byte 程序核对 313 项实测来源、26 个交付文件、301 项未改的 Stage 1/A3 输入和最终源码；643 个读取过的文件在检查结束时保持原字节。父 A2 源码直接从 Git 固定 blob 读取。

## 固定证据

| 对象 | 固定标识 |
| --- | --- |
| 执行前合同 | commit `0a2dfd1d422bca5501b059b6b3680118d16cd133` |
| Stage 1 产品与公开 facade | commit `af7cf38b8856bb5f28ee0daab0b6cc4aa3efe225` |
| Stage 2a 发布 | commit `8176ee3ecee54ac72afd3ceef9745b32671a7c01` |
| 作者 PROVENANCE SHA256 | `d862788c63b61d9681fc3c172e564e4aa887a2566f1383101203432eed2bc203` |
| 两次成功测试 source manifest SHA256 | `a4b6ec7d9014b9fd3cb10adcc253945b0e993232aa5a3051ee07119ba443f2e3` |
| 独立 REVIEW_RESULT SHA256 | `5ffbdfd5f5d564511cd752280be1d84e5705c96b4918dd4fbca95dfd922ee906` |
| 独立 CHECK.py SHA256 | `9e79bb0b00e0d4475edf53d0264750c1f074d29e43a2b0a88b37582f3d756874` |

[已发布 PROVENANCE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8176ee3ecee54ac72afd3ceef9745b32671a7c01/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/stage2a_material/PROVENANCE.json)已由审阅方直接读回，与 ROG 封存原字节一致。[原执行前合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a2dfd1d422bca5501b059b6b3680118d16cd133/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/EXECUTION_CONTRACT_ZH.md)不改。本复核不把 Stage 2a 改称完整 Stage 2/3 已通过。

## 功能与数据对应

### A2 抽取保留原计算

原 new 中 source/profile/rows 身份计算的 2882 字符块与新 inspect_inputs 逐字一致。原 getters 与完整 propose 尾段也逐字一致。新 new 只接收同一个检查结果，仍初始化 attempt=None、candidate=None；borrowed_inputs 只返回不可变借用。

新增 identity 给出 dataset、profile、dataset bytes 和原 working-bytes 公式。该公式是原内部缓冲计数，排除 borrowed inputs、allocator 与 RSS；它不是实测整进程峰值，也不自动约束来源读取、JSON 解析、owner 检查和 I/O。

inspect_inputs 不执行 temporal-credit 的数值/时间关系检查。因此材料可通过历史 codec 后，在真实 credit 中产生原有错误；编码阶段没有保证学习成功。

### 来自实际当前源的材料

from_current 进入实际 A3 artifact/bundle owner 与 CURRENT 重验闭包，从实际 port 的 borrowed_inputs 冻结完整 HEPTACH1 bytes、source receipt、contract、单坐标和全部 rows。proposal ID 与预算由调用者给定，其余 request 身份取自 port；下一代使用 checked next。

validate 对 dataset/profile/bytes、generation、单坐标 mask 和请求预算逐项检查，并把 source receipt 的 bundle、scope、声明 frontier、generation、semantic head 与 encoder 与完整材料对应。registry receipt、bundle-owner head、payload pin 和 semantic-head digest 继续保留各自含义，不能替代调用时真实 row/model owner 的权限读取。

有限 profile 另限制 dataset/working 各不超过 1 MiB、steps 不超过 64、elapsed 为 1..=10,000,000 μs；旧 A2 propose 的算法未变。

### 冷编码只恢复数据

request/material 使用固定域和完整 canonical JSON tuple，u64/i64 保留整数；材料读取上限 1 MiB，HEPTACH1 上限 16 KiB 与原 A1 codec 一致，rows 为 1..=64。decode→typed validate→encode 必须与原 bytes 全等。

cold from_bytes 路径只有历史解析、static inspect_inputs 和 strict head decode，没有构造 port、propose、credit、candidate 或 live permit。材料不拥有当前执行权限；两类 authority observation 和 durable admission 尚未接入。

## 已执行的有限验证

| 执行 | 原始结果 | 实际范围 |
| --- | --- | --- |
| material_round1 | 3 passed，0 failed，0 ignored | 实际 A3 发布/回读/bundle/CURRENT，完整原对象与编码往返，请求/row 身份不一致拒绝 |
| a2_compat_round1 | 17 passed，0 failed，0 ignored | 原 A1/A2/outer 构造、真实 credit/forward、NoUpdate、原错误与门槛回归 |

三项材料测试保留 9 次受控 artifact publication、3 次 bundle append、6 次 payload readback 的实际日志。材料往返为 3461 字节，源 payload digest 为 `06fa7e4230ddeb8429d4a84b87135b90a0f024bdefc983de6757476a38f45074`。fixture private projection 函数与 A3 原函数逐字相同。

材料路径不调用 propose，新增材料路径 credit 数为 0。A2 回归中的实际 credit 是独立执行，不能拼接为 material→durable→credit 整链已通过。两次结果重复列出的 8 个旧 raw fixture 只是辅助文件索引，本阶段没有新执行旧 raw cold probe。

这里是缩减的隔离 workspace，使用自己的 just recipe 调用 cargo test --offline --locked；不是原 monorepo、nextest、完整产品部署或全部 workspace 资格。既有外部 package 的 version/source/checksum 全等，仅新增本地 temporal 研究包。

## 格式化、未知封存与保留限制

A2 两文件及 fixture_projection 最终字节与实际测试时完全相同。五个新文件在最后 just fmt 中改变；逐文件读核可见 import/module 排序、换行/尾逗号和闭包 expression 的格式化 block。最终版本未重跑测试，静态读核不算一次新的执行。

原封存 job `1a29695cd69-d253-1f78` 返回 launch_unknown。后续 status 找不到 job 目录、unit not_found、cancel_unknown，仍不能证明它成功、未执行或已终止。完整观察保留在 UNCERTAIN_SEAL_RECORD.json。作者从严格匹配实测清单的输入另建隔离目录封存；独立工具确认新 job `1a2969b4a99-d253-1fdd` 为 succeeded/exit 0。新结果不把旧 unknown 回填成成功。

A3 临时 fixture 工件随测试结束释放。保留的是源码、实际断言、日志与 pins，不能称临时材料二进制已单独归档；Stage 3 仍须保留真正 typed journal、witness 和 canonical material。

A2 改动 40 行；新 temporal 六个 Rust 文件及 Cargo.toml 共 607 行，合计此代码/manifest 切片 647 行。八个变化的 Rust 文件在 500 行内，最大 343 行。这不宣布整个 workspace 满足字面 500 行门槛；原 Stage 1 lib 的 579 行例外仍由既有 qualifications 记录。

## 附件与下一阶段

REVIEW_RESULT.json 保存计数、父/最终 pin、真实测试结果和未闭合项。CHECK.py 为只读核验程序；REFERENCE_INPUTS.json 保存直接读取的父 Git 对象、最终 source pins 与新封存 job 独立状态。

作者两条测试命令 wall time 约 10.358 s、7.453 s，含各自编译/命令范围；独立 retained-byte check 约 0.067 s。这些不是学习收益或吞吐测量。未知封存没有可核实完整成本，不能记作零。

后续仍须验收一次 live admission/permit、run 再次进入实际源及两类 authority、原 attempt 的真实存在与调用计数、持久化不确定状态、cold 不重算及不恢复 permit。AdmittedUnknown 不能推出历史调用数为 0；selection/adoption、真实用户轨迹授权和 RSI 继续单列。
