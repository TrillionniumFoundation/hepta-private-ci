# B1 两组准入资格：实施者静态自查

状态：源码候选；本报告不是独立同行审查，也不是执行结果。两源码均已完整读回并与写入文本逐字比较；未 import、未 AST/数值运行、未读取正式数据。

## 固定接口与范围

入口为 run_admission_qualification(output_root, *, source_root, origin, after)。
source_root 指 B1 根目录，含 source/、protocol/ 与 SOURCE_MANIFEST_B1.json。
output_root 必须不存在，其 parent 由外层先创建。原两组资格保持不变，不执行原 20 / gross 2。

外层负责在参数/源码检查之前调用原 prospective_start.capture，再实际验证 runtime_owner 并取得 after。两样本须原样传入。helper 保存原样本，不把人工样本当真实身份认证；负例只改深拷贝。后续完整费用与资源范围仍由外层实际计量。

## 组一：真实 initial_shared 与九个单点拒绝

正向使用实际 origin/after 和明确标记的人工 history 两份报告。独立比较 active_ns 与原单调时钟差、CPU 与原 cgroup counter 差；历史合计必须仍为 null，不能产生历史 COMPLETE 行。

九个负例固定为 clock、time namespace、boot、controller start ticks、controller parent、cgroup、CPU 回退、legacy accounting_mode、history null 被换成 0。每个实际调用前保存完整 INPUT 与同步 CALL_BEGIN；随后保存生产返回或实际 ValueError 类型、文本、完整 traceback。没有只留下 PASS 计数。

legacy_mode 只验证 initial_shared → contract 的实际拒绝；没有声称动态验证 science_gate.admit_study_header。

## 组二：真实 assets 与两个拒绝

所有非 payload 角色都是小型 inert 字节或明确人工 JSON。A2 的角色文件写明 NOT_QUALIFIED_NOT_EXECUTABLE_NOT_A2_PASS；人工 curator metadata 也写明非实际 curator PASS。它们只用于 assets 的字节/角色门，不传给 science_gate。

正向实际复制一份非 ELF 的 a2_binary 角色小文件，逐字比较原件和目的文件，并核完整 receipt 的角色、输入 manifest 与 deferred metadata。人工 E input/label pin 指向两个从未创建的路径；两路径必须在调用后仍不存在。

同一 root 的第二次 assets 调用必须 FileExistsError，原件、已留存目的文件及原 receipt 的身份都不变。之后不消费这个被拒绝输入。

错误 origin 案例使用新人工 root。正确原件与原 manifest 留存；另造同长度、一个字节不同的实际文件，令新 manifest 声称它仍有正确原 SHA。destination 与 claimed origin 的 bytes/SHA 一致，所以应走到真实 pinned 原件的校验失败，而非只触发两份 metadata 不相等。要求无目的文件、无 FIXED_ASSET_ADMISSION.json；允许 assets/ 空目录出现。之后不修复并重试该输入。

## 原件保全与停止条件

资格只读回自己的人工文件和已固定源码/合同，不打开正式 T/V/E 文件。
每个案例保留完整原输入、BEGIN、原返回或原异常；wrong-origin 还同时保留实际错误字节的独立 pin 与错误声称。
首个非预期异常或后置断言失败直接停止，保留 FAILURE 与已有目录；不会执行余项或自动重试。若证据写入本身失败，不能生成 PASS，先前 BEGIN/原件仍保持。

成功时固定为两组、十三次生产函数调用：initial_shared 十次、assets 三次，其中正向两次、拒绝十一次。合计只是有限准入资格，不是模型效果、56 unit 研究或正式预算可达性的证明。

## 未被这一资格证明的事情

- 没有调用 science_gate、curator、A2、Reader、native、学习方法或子进程。
- 人工 history 的 retained 标记仅属于明确标记的 fixture，不代表真实历史费用完整。
- helper 的 SOURCE guard 固定实际使用的两个生产模块、manifest、合同及自身；完整外层 bundle 与真实进程身份由独立 wrapper 守卫。
- 已加载的同路径模块只在可信冻结 controller 中复用；本片不证明对任意恶意 sys.modules 或进程内代码替换的隔离。
- 文件同步服务于进程失败留痕，不声称目录树具有掉电原子性；生产函数的目录建立和留存语义保持原样。
- 实际 runtime 两样本的差值只覆盖它们之间的原区间，不是整轮资格或历史科学工作的成本。

待根和 cell_research 全文独立审查后，合入其唯一外层 runner 与完整 freeze；本文件不授予执行权限。
