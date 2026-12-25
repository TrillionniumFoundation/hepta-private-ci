# 联合参数单步资格：入口与外层独立静态复核

结论：当前 Stage C/D 未见确定功能错误。范围为完整入口、来源门、记录写出、已复用 Owner 及等待收尾；这是执行前静态复核，不是 17 例资格通过，不代替最终 freeze、实际 Git 回读和真实 H 退出。

## 固定源码

共同根为 `/tmp/hepta-ndu-joint-step-qualification-282018167c22-v1`。

| 文件 | 行数 / 字节 | SHA256 |
|---|---:|---|
| source/gate.py | 192 / 9853 | de7ce975109ba3849bc748c6de8c4c3c93c196dcee637051797647e8edb9f265 |
| source/qualify.py | 179 / 9160 | a1ed4d453fdf9e07f7511c91a23321825a2e24717e9c25b5da0613a912627632 |
| execution/collect_once.py | 229 / 12098 | 384852f67935bfa15dd4325fea4570a34470116288023fb3fae908b29de6e929 |
| execution/ownership.py | 152 / 7343 | a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372 |
| execution/EXECUTION_PROTOCOL_ZH.md | 19 / 2871 | d2f9ac872d016b39bb409d7100cf94a0ec892aa9980eef108e938268966cafec |

Stage C 清单 SHA `ea63e20a55668c91dcd0a86101f7491350e2646c1387e00154fa8c29ed73f928`；Stage D 清单 SHA `317987848391d1f46ec3c145e4a11f0fa13772d63d1c7843dc91a8d1f1f6906c`。

实际只读工具 `deaaf0/0`、`ca9015/0`，并以 `bf6c7b/0` 补齐截断的 collector 尾部与 Owner 开头，完成全部五件全文阅读。`8a07c7/0` 只读既存 runtime 文档及指定身份；`482099/0` 读取既存元数据原回包的 status/logs。没有启动新远端作业、导入候选、NumPy 或任何数值例。

末次元数据检查 `db627c/1` 检测到科学协议一行目录说明已修订，未写成“原字节未变”。随后 `d57315/0`、`a0b18f/0` 读到作者保留的旧稿及完整最小 diff：仅明确 source 下唯一 references 子目录及其中五文件，与现 gate 一致，无执行内容改变。当前协议 4790 B/SHA `d7612a584f85f640caf07452d1725f40a61d79eef59a1d4a5648c7ce6e55256d`；diff SHA `dd5e24c6894cb22805e9af1249d53272165eb8e14d0e6f5503652402957e797b`。Stage B 旧清单仍按旧协议身份解释；最终 freeze 须绑定当前协议。

## 来源与运行时

1. 科学 bootstrap 在导入 gate 前核 freeze 的 SHA、精确文件集和每个科学源码；gate 随后核五个 references、独立出版回执及运行时文件。科学模块在该完整 snapshot 后才导入。outer 先核自己和 gate，再调用同一 gate，额外覆盖仅来自已核 execution 源身份。
   `extra_sources` 的实际调用者仅传 outer 已验证的三源、execution freeze 与两份 publication 身份。因此 parent 的 `__main__` 对应 collect_once，后续 `joint_owned_process` 对应固定 Owner；child 调用不传这些额外身份。连续绑定为：命令行固定 execution publication SHA → 回执内 execution freeze SHA → 该 freeze 内 science freeze 与 science publication 精确身份 → science 回执内 science freeze SHA。两份回执还分别核 all-source-readbacks 和真实 ref 退出字段；并非只凭一个 commit 字符串判断发布成功。
2. `-I -S -B`、无优化、空 cache、明确 sys.path、无 sitecustomize/usercustomize 均有实际条件门。首次 NumPy 导入后检查所有具文件属性的已加载模块均在绑定身份内；parent 不导入 NumPy。
3. 原 Python/libpython/venv 链与 NumPy 基础字段来自固定投影；额外 703 文件文档与新 NumPy 三目录清单另核。源码逐次扫描所声明的 stdlib/NumPy 文件集合并比较内容身份。这里只审消费逻辑，没有在本地替它执行远端 903 文件遍历。
4. `NUMPY_METADATA_ACTUAL.json` 明确为派生回执。其绑定的原私有回包 SHA `29f711e225e68071a24f13693b2237e567d3ba06c8f627840c756a974d12c1bb` 实际保存同一 job 的 succeeded/0、无超时、complete/durable/confirmed 及 134/0 双 EOF；stdout 记 903 成员、460136 B、SHA `29a20b00460d9c44dba560eb9e815594e7db6d462429ebc1573d0f90e61071ca`。这是元数据过程事实，不能当作新数学资格或候选导入成功。

## 记录、失败与阴性结果

Ledger 的每个 check 名称唯一、失败先写原记录再抛出，写出和阶段 artifact 的 I/O 错误永久保留。三个原主案例、八 primitive、六 envelope 按固定顺序执行；最后核 17/193/210 及预声明主工作调用。

科学 RESULT 只在无错误、完整身份一致及 deadline 内置 passed；最终 MANIFEST/stdout 之后仍有时间门。外层再核完整子目录清单、实际 records 行数、RESULT 的各类计数、工作账、来源、无 FAILED check/error/io_error。主接受数量没有下限，NULL 和非正的数学下界不会被当作实现故障删除。

早期 bootstrap/snapshot/output/journal 创建在主 try 之前，末次 RESULT/MANIFEST/stdout 也可能失败；协议正确保留“只剩外层真实退出及可得 partial”的边界，不保证任意失败都有完整科学 RESULT。

## 真等待与时限

collector 在 Popen 前固定 `deadline=launch_clock+120`，只把余量交 Owner；返回时再次检查绝对时刻，迟观察到退出也保守计为超时。115 秒工作闹钟只是内部写出预留，真实父进程的 120 秒界不会重新起算。

原 Owner 保留 WNOWAIT 观察、同一创建所得 PID/进程组、一次组清理、真实 `Popen.wait(5)` 和独立 5 秒 adopted drain。三个清理阶段分别 try，日志错误由 emit 锁存且不阻止后续清理。通过还要求 actual child exit=0、非超时、ECHILD/observed=[]、双流关闭及无 I/O/身份错误。

outer 175 秒尾部门与请求 H180 秒相互分开。最终是否完成仍必须读真实 H succeeded/exit0、无取消/超时及双 EOF；内部 passed、MANIFEST 或 Python 的返回意图均不能替代。此预算也不构成任意文件系统 I/O 必在指定时间内结束的证明。

本报告没有审阅尚在生成的 freeze/staging 代码或正式请求，也不把列举的 runtime 文件扩大为 OS 全库、硬件或任意进程篡改的完整性证明。A/B 原审阅范围和唯一零根预期修订保持不变。
