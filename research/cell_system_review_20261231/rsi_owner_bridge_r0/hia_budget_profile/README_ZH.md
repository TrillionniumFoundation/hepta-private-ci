# 新 R2 单侧协议的 HIA 预算数值换算核

日期：2027-01-02。范围：独立、无状态的整数换算与原生资格检查。原 owner、Rust、旧 OPE、R1/R2 和父目录已冻结的 11 个文件均未修改。

本部件把下一步生产接线所需的一项数值操作落实为 HIA：从已冻结的比较总数和同一 family 的预算，计算每个单侧比较所需的逆预算。它不创建第二本风险账、不分配或消费预算，也不认证候选、outcome、任务、采用或 NextUse。

## 接口与拒绝语义

```text
rsi_budget_inverse_alpha(alpha_ppm:u64, comparison_count:u64) -> u64
```

令 `A=alpha_ppm`、`K=comparison_count`。允许输入为 `1≤A≤100000`、`1≤K≤1024`，并计算

\[
D=\left\lceil\frac{10^6K}{A}\right\rceil.
\]

| 条件 | 结果 |
| --- | --- |
| 输入形状合法，且 `D≤2^20` | 返回精确 D；必有 `10≤D≤2^20` |
| 输入形状非法或 D 超出范围 | 返回 `2^62=4611686018427387904` |

调用方必须严格验证整数结果在 `[10,2^20]` 中。用非零判断会把拒绝哨兵当作有效预算。原生 ABI 接收 u64 字；Python 参考入口另外拒绝布尔、浮点、负数等宿主表示，不能把这层类型检查说成机器 ABI 区分了 Python 类型。

`A=3,K=1` 返回 `333334`；向下取整会超过原预算。`A=1,K=2` 所需 D 为 `2000000`，必须拒绝，截到最大 D 仍会扩大错误概率。`K=1024` 时，A 为 976 拒绝，为 977 返回 `1048107`。

## 算术证明及统计合同边界

先验证形状，再用 `select` 将不合法输入的两个算术操作数都替换为 1。随后仅对安全操作数计算

\[
N=10^6K,\quad B=N+A-1,\quad D=B\mathbin{//}A.
\]

对所有原始 u64 输入，替换后的 `A≥1`，且

\[
N\le1{,}024{,}000{,}000,\quad
0\le A-1\le99999,\quad
B\le1{,}024{,}099{,}999<2^{30}.
\]

因此在已声明的 HIA 无符号语义下，乘、加不溢出，减法不下溢，除数不为零；非法最大 u64 不会先参与危险算术再被拒绝。正整数的该商正好是向上取整。有效输出满足

\[
A(D-1)<10^6K\le AD,\qquad K/D\le A/10^6.
\]

若事前注册的至多 K 个比较各自具有错误概率至多 `1/D` 的有效合同，并集界给出同一 family 的总错误上界；并集界不要求比较之间独立。数值核本身不验证这些前提。

这里的 K 必须是**新单侧协议事前冻结的全部比较及方向**。旧 OPE 的分子、分母、双侧及多项证据有自己的倍数和合同，不能因字段都叫预算就换成这个公式。原 CAS owner 已消费的 family 额度也不能同时支持旧 gate 和新 R2 的另一组选择而不重新计入多重性。具体接线义务仍见父目录 [OWNER_INTERFACE_AUDIT_ZH.md](../OWNER_INTERFACE_AUDIT_ZH.md)。

## 实际证据

Fraction 参考与独立商余检查使用不同计算路径。作者的参考检查核了 5,366 个不同 u64 输入对，包含所有 1,024 个 K 的可表示域切换点；另核 10 类宿主非法输入。该检查没有穷举全部 102,400,000 个形状合法输入对。

冻结原生 workload 为 361 个不同输入：222 个有效结果，139 个拒绝结果。独立复核进一步分为 93 个整除、129 个非整除、123 个 D 域外和 16 个非法形状。最终实际结果为：

| 原生执行侧 | 冻结夹具 | 实际函数调用 | 不匹配 | trap | 退出码 |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline | 361 | 361 | 0 | 0 | 0 |
| candidate | 361 | 361 | 0 | 0 | 0 |
| 合计 | 361 个不同输入 | **722** | **0** | **0** | — |

两侧均为 `warmup=0,repetitions=1`，同一个 HIA 直接生成的共享 ELF。它们是重复资格观察，不是两个独立实现，也没有性能或模型收益优势结论。原始逐例返回已实际读取并与冻结期望整数逐项核对；没有用期望值代替观测。服务确认完整工作负载、完整报告和终止，返回 `unchanged`，`adopted=false`。

源文件 SHA256 为 `6bc2fbc38421e995059095fbcb888fd2dbaf33f24fa225e8b30f4c7606d6a75b`；workload 为 `8b71b6bff9f5aceb80a786653b8f73c37b7cceba86dc13376acc024cb7abab19`；实际 ELF 为 `ca97ad8e28631381f59f95b76ee04d492bf8f7ec587426ab844bb2efe3214a78`。全部 722 次观测保存在 [NATIVE_CASE_RESULTS.json](NATIVE_CASE_RESULTS.json)，身份和验证范围见 [NATIVE_RESULT_SUMMARY.json](NATIVE_RESULT_SUMMARY.json)。

## 保留的失败与修订

首个 context 的总准备期限仅 120 秒，构建、验证和审查期间已过期。第一次 evaluate 在 context 检查返回 `E_HIA_BUDGET`，进入原生执行的调用数为 0。随后为相同源码和 workload 建立新的不可变 context，将准备期限设为 1,800 秒，原生执行上限仍是 30 秒，重新取得其绑定的 Core/构建/编码回执。两个 context 的 Core 与 ELF 摘要相同。第二次 evaluate 才实际执行上述 722 次调用；没有安排长实验或隐藏首次失败。

独立静审还发现 Python 辅助 `range_certificate` 曾允许布尔值表示的 1，主 `inverse_alpha` 已拒绝该输入。辅助函数已加入相同的严格整数守卫，针对类型的检查通过。主换算函数 AST、HIA 和全部冻结数值期望未变；该修订完成于实际原生执行之前。首次本地检查、旧身份、修订和第二次本地检查分别保留于 [EXECUTION_VERIFICATION.json](EXECUTION_VERIFICATION.json)。

## 已证明与未证明的范围

新 context 的实际 Core admission 和 encoding_check 均通过。后者是同一安装实现对完整产物再生成并校验编码身份，不能排除共同实现错误。`int.div.checked` 及本核的 checked 乘法不在当前独立 Safe Core 的支持操作集合内，因此**未取得独立 Core→ELF 全输入精化证明**；没有借用 R2 crossing 的证明，也没有修改资格或门禁。

前述全 u64 算术界是源语义上的数学推导，722 次实际调用是有限原生功能证据，二者不能合并成完整机器正确性定理。实际 owner 接线还要绑定新协议、预算来源、全部候选方向、原证据和事务恢复；本纯核不承担这些权限。模型 token、发现时间等外部成本不完整，不能据此宣称净收益。研究任务、真实采用和预算账本写入均为 0。

## 复现

```sh
python -B check_reference.py
python -B make_workload.py --output /tmp/budget_profile.workload.json
```

生成的 workload 应与仓库冻结文件逐字节一致。`verify_native.py` 只读取已保存的 workload 与 native_runs 对照，不加载 ELF、不再次执行科学任务。原始服务完整 measurement 工件被保留；本次只读取前 65,536 字节，其中全部 native_runs 在第 61,352 个字符处完整闭合。公开结果是这些观测的投影，不冒充已下载后面的完整 VM/cost ledger。

独立复核及实际比较范围见 [REVIEW_ZH.md](REVIEW_ZH.md) 与 [INDEPENDENT_CHECK.json](INDEPENDENT_CHECK.json)。
