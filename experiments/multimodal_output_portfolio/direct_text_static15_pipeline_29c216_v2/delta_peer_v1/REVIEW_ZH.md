# Static15 文本 V2：最小控制流修订独立审阅

## 结论与范围

在本次限定的源级差分、完整文件身份、AST、归档与安装接线范围内，未发现新的确定阻断。V2 的两处 `return` 确已移出同一个 `try` 的 `finally`；没有增加异常抑制、warning 过滤或成功状态捷径。该结论允许根继续审阅、发布和独立 source-only 准备，**不是 V2 已在 Python 3.14 下成功运行、也不是科学结果通过**。

绑定作者包 `runtime_hia_direct_text_pipeline_v2`，HANDOFF 8,647 B / `0e584304c2ed1afd9e53e3b25b13a40230813c10d6722430b57f556c9be4589e`；源 MF 22,999 B / `833209d18a4bf208cf06927b6f628b3f45d599d7ec9fae65278ccec1d43d048c`。旧 V1 MF 为 `9f9734f3287a0662106cb2609be120c394e6358fcd448679ee22463a65bc11cc`。

## 三个源文件的精确变化

| 文件 | 变化 | 独立核验 |
|---|---|---|
| `execute_once.py` | 最后一个 `finally` 中的 `return 0 if passed else 1` 移到该 `try` 后 | 整模块 AST 等于原 AST 的单次语句移位 |
| `run_fixed.py` | 同上 | 整模块 AST 等于原 AST 的单次语句移位 |
| `runtime_contract.py` | PROFILE、OPERATION_KEY、SOURCE_ROOT、OUTPUT_ROOT 四个 v2 身份 | 除四字面值外整模块 AST 完全相同 |

两个函数的异常捕获、失败原件保全、关闭、源后验、归档、最终 receipt 和打印顺序均未改。移动后，`finally` 自身的异常可以传播为失败，不再被该 `return` 覆盖；已被原 `except BaseException` 捕获的科学错误仍经原错误状态与最终门返回非零。此次不以异常 fixture 调用候选来证明这些性质，而以完整 AST 转置及逐段控制流阅读为据。

全部 148 个 payload 名称相同；只有上述 3 个文件不同，其余 145 个逐字相同。作者列出的 94 个继承成员与 37 份保存输入也逐项核对了原字及 MF。原 201 named calls、458 typed、两 bundle / 八 payload、752 个保存 logit 词、六份 IAV 原字比较、原 owner / codec / static15 费用、两行已曝光 development 范围及所有科学资源预算未改。旧 128-payload 门及其未被此新 8-payload profile 冒用的范围仍继承 V1；本次未重新宣称对 145 个未变文件做了一轮新的全文语义审阅。

## 源安装与身份

完整检查了 `PREPARE_SOURCE.py`。它与 V1 的差别限于 source/packet/gzip 身份、独立 v2 根和 `source_preparation_v2` 名称；未新增候选导入或执行。安装器只在 owned 新根中 create-only 写源、全字读回、AST/compile，并封存静态 ZIP。

独立读取 `SOURCE.original.zip` 的全部 149 个成员，核实实际 namespace 是 `source/<MF-relative-name>`，每个成员的完整字节、SHA、CRC、EOF 和唯一集合均与源码相符。完整 packet 的 149 个 base64 成员、gzip→packet、wire 中 preparer 原文、normal 的 `stdin` 与 wire 原字、`-c` 与 installer 原文均一致。没有将 JSON 数值经 JavaScript Number 重编码。

安装根为 `/home/qian-qi/work/ndu-direct-text-static15-29c21622-20261227-v2`。source-only key 为 `ndu-direct-text-static15-source-29c21622-20261227-v2`；实际科学 key 为 `ndu-direct-text-static15-first-29c21622-20261227-v2`。两者分开，且都不覆盖 V1。正常安装 120 s / 512 MiB / 1 CPU / nice 15，内部 CPU 60/75、协作 90 s；科学 normal 360 s / 2 GiB / 1 CPU / nice 15，原内部科学预算不变。publication 和 authorization 模板仍要求根填写真实发布/授权身份，空值不代表通过。

## 独立检查原件与一次审计器纠正

本目录首轮 metadata checker 错把源 ZIP 的成员名当作裸相对路径，实际在 `ZIP149_unique_exact_namespace` 处退出 1。原脚本、REQUEST、完整 stdout/stderr 和 PROCESS 均保留。该错误属于本审计器的 archive namespace 假设，不是作者 ZIP 损坏；未执行任何候选或科学函数。

另存 `metadata_attempt2`，唯一更正是要求完整 `source/` 前缀并按该前缀映射到 MF。第二次 metadata/AST 检查 exit 0，913 项通过，stdout 178 B、stderr 0，父观测 0.542976315 s。没有自动重试任何科学任务。详见 `AUDITOR_NAMESPACE_CORRECTION.json`。

本次源 AST 为 83 份 Python 加 1 个安装器；未导入、未执行这些模块。当前本地 AST 不代替 ROG Python 3.14 的实际 source-only normal。作者原 `FINALLY_CONTROL_STATIC` 也明确保留这个实际门。

## V1 新实际发现及剩余门

根报告的 V1 source-only normal `1a2b955db69-49c7-13b3` 虽 exit 0，但 stderr 329 B 包含两处 `return in finally` 的 Python 3.14 SyntaxWarning；V1 尚无科学调用。此项由根的实际消息提供，本次没有另取 H 原流，因此不声称本代理独立回读了该 329 B。旧 V1 peer 原文未改，且其 HANDOFF 与 REVIEW 的 SHA 已复核不变；新限制独立写于 `V1_LIMITATION_ADDENDUM_ZH.md`。

下一实际门仍是根对同 V2 源的正常 source-only 安装、Python 3.14 编译与完整两流检查；随后才是独立授权的唯一科学运行及完整 typed / payload / archive 验收。V2 本次审阅没有提供任何新的模型、codec、目标、native 或 H/Git 调用，也不把 source-only PASS 当作输出质量提升。
