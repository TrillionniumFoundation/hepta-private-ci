# 执行前审阅修正 v2

原 freeze.json（SHA 5476d757fa80f60605d52d3b4ebf0bbca3886bb991f5a9a314908e941a3c6cd1）、build_and_run.py 和 verify_native.py 原字节继续保留为 pre_review；没有在该版本下编译或执行原生内核。独立 runtime 审阅确认整数界、七机器字 ABI、状态拆分和拒绝不写的实现未见实质错误，要求修正失败时的计数口径和计时范围。

新入口为 build_and_run_v2.py，子进程为 verify_native_v2.py，执行冻结文件为 freeze_v2.json。Core、输入、oracle、1,039 个计划调用和通过门槛不变。子进程脚本只改变冻结文件身份，不改科学用例。

父进程现在分别记录 expected_native_case_count=1039 与 observed_native_case_count。后者仅数原始 stdout 中已成功解析、kind 为 dot/finalize 的逐例记录；没有任何可解析逐例记录时为 null。未知或未形成记录的调用不能从计划数量推断。原始输出保留，不能解析的行计入 malformed_output_lines。native_observation_complete 还要求子进程收集及终端汇总通过、完整观察到 1,039 例且没有畸形行。原 campaign_complete 字段改为 collector_case_count，避免把一份子进程收据等同于完整科学执行。

原 total_wall_ns 改为 post_import_wall_ns，并明写从编译器 import 与来源核验之后开始，覆盖 verify/emit/link/子进程与证据处理。它不代表冷启动总时延；H runtime 提交/传输时延另行记录。
