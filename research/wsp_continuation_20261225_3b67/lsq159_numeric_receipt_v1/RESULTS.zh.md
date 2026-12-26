# LS159 精确数值回执资格：唯一 q1 通过

唯一执行键为 `wsp-3b67-lsq159-numeric-receipt-synthetic-v1-q1`，ROG 原 job 为 `1a2b00cf77c-d253-2b211`。已收回原 request、started、child、exit、exit witness、stdout、stderr 与独立 process_status；可信终态为 succeeded / exit 0，输出 complete、durable，未取消、未超时。没有重新运行。

## 实际结果

14 个 unittest 方法全部通过，17 次合成 receipt review 全部完成，无 skipped、expected failure 或 unexpected success。状态分布为：6 个 NUMERIC_CERTIFIED_PROPOSAL，1 个 NUMERICAL_INADMISSIBLE，5 个 NOT_EVALUATED，4 个 UNKNOWN，1 个 NUMERIC_REFUSED。所有结果保留 decision=null、quality_evaluated=false、adoption_authority=null、production_eligible=false。

独立手算例验证了原 R 球边界、下一 F64 字的精确球外拒绝、固定 λ 的正松弛项、非对角 2×2 精确解，以及有效但宽松的 gap=8192。资格未引入 gap ε 门。错误终态、实际 readbuf 改变、拒绝输出被写、metadata bool→int 变化等分别进入预声明的 UNKNOWN/NOT_EVALUATED 路径，不被计为模型质量拒绝。

这是合成记录与精确数学检查器资格。MemoryReader 的 109 次工件读取全部是内存 fixture 读取；真实 model、teacher、TEST、Core、native、owned、backward、kernel 调用均为 0。未执行完整 LDL159 原生核，没有读取真实 TRAIN/TEST 或改变 direct/Adam/ACT2 源。

## 成本与身份

- wall 0.7058455960359424 s，process CPU 0.690309741 s；unittest 自身日志计时 0.671 s。
- max RSS 28244 KiB；实际 cgroup memory.max=268435456、cpu.max=100000 100000，nice=19。
- Python 3.14.4，实际 executable=/usr/bin/python3.14；独立 no-site 执行，stdlib，无依赖安装。
- 16 个冻结文件，加 FREEZE 和批准文件，全部 before/after 一致。
- 原 RESULT.json：6,876 B，SHA256 `90e2d51191f5ebee12e3ca2f93e3257b9268c16bd42b102f1bd6d6bf347270e4`。
- 原 REVIEW_RECORDS.json：206,635 B，SHA256 `deb721537e22d7b33324fc7d72defb3f18c519c65ef59b2a73a932c5e2c671c4`。
- 原 unittest.txt：1,883 B，SHA256 `b1d9e86e7fc4e9eaa35572e4a4b043919002982c95f5046ca36c4775a1bd67cf`。

完整 review 记录按固定 version 分四块读取，各块 SHA、偏移、EOF 和最终整文件 SHA 均核对。一次尝试用 read_multiple_files 读取超过 65,536 B 被工具拒绝；没有执行科学，也没有改变文件，之后使用工具指定的 binary_read 原版本读取。

原协议、源码、FREEZE 和 AST 准备回执保持原字，其中 prepared_not_run 是执行前的历史状态。实际结果以 collected/run_q1/ 与本报告表示；不把原准备文件重新命名为成功。

## 未授予的权限

本次仅验证 checker 的内容关系与精确证书数学，服务认证、编译源码到 image、buffer 不别名和完整原生核终态仍依赖外部可信链。数值证书不能替代任务质量门，也不能授权参数写入、inverse 或生产采纳。完整 LDL159 核预算与实际调用资格仍由独立任务处理。
