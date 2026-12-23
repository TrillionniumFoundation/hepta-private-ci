# State-flag 执行三源独立静态审阅

## 结论

完整阅读 state_flag_gate.py（103 行）、run_state_flag.py（73 行）、collect_state_flag.py（119 行），并解析三个 AST；未发现确定的功能阻塞。原科学 V2 三源保持不变。另全文核对将机械复用的 Owner a242cbb4，读取旧 RUNTIME af63a277 的结构及旧训练/checkpoint 写入的相关源码段。

这不是实际运行通过：没有导入候选、Torch/NumPy、调用 Owner 或信号、打开 NPZ、构造模型、执行 forward/BP/训练，也没有查询或启动远端任务。三源读取/AST 为 12a7d4/0，Owner 只读为 b9b19b/0，runtime JSON 结构只读为 4d723d/0。

## 来源与 STEP600

- snapshot 在科学模块导入前核正式 freeze、任务根的普通非链接文件库存、全部文件身份、originals 指向的保留原件身份以及已发布源码收据。末尾重复 snapshot 并逐项相等。
- OLD_SCIENCE_MANIFEST 对每个 seed 的 actor、generator、STEP600 身份进行对照；原 fit RESULT 必须 completed、600 updates、相同 seed，final_checkpoint 的 step 与 checkpoint bytes/SHA 必须匹配。字段格式与已读 train_shared_credit.py / credit_training_state.py 的实际 writer 一致。
- 原权威终态限固定 job 1a2a177e79f-d253-10685，检查 succeeded/exit0、未超时、输出完整持久及终态确认。旧真实模型参数与 STEP600 的逐字节比对由已审科学 IO 执行。旧训练的完整日志审计不在本次重新运行或重算范围。
- 正式 freeze、实际 ordinary-file staging、发布 receipt 和原输入 bytes 仍应由根完成。此次只核验证据消费逻辑与格式，没有读取三份 checkpoint 数组或再次审计旧训练全部原件。

## 导入与 runtime 范围

parent 使用 -I-S-B；在 stdlib 门后加载旧 Owner，因此不会先导入科学包并造成 parent 科学线程。child 使用同一固定解释器 -I-B，以保留真实 venv package 环境；通过 snapshot 后才将固定 source 目录放入 sys.path 并导入 runner。

末尾八个科学模块必须来自固定 source/*.py。proposal_masses 确实导入 coupled_uniforms，故该模块的终态门与当前导入链一致。模型执行入口已经要求 no_grad 和全部模型参数 requires_grad=False；此次代码没有 optimizer 或 backward 调用。

RUNTIME af63a277 包含解释器、venv 配置、libpython、NumPy 的 4 件和 Torch 的 7 件，共 14 个选定文件及声明的 link chains。新 runtime_check 的字段与原 JSON 相容；逐件解析路径/普通最终文件身份均纳入首末检查。它不是完整 stdlib、完整 wheel 或对抗恶意解释器证明。本审阅只读取已有 JSON，未重新探测远端文件；根已有 fresh 元数据观察另行归档。

inventory 约束固定文件库存及普通非链接目录；不把普通空目录的名字说成独立的数学来源证明。入口本身的可信字节依赖已发布源码与固定实际命令，不能将执行后的自查扩大成对任意替换入口的安全证明。

## 真退出与清理

1. 只有一个固定 CHILD_REQUEST 和一次 Owner.launch；没有重试分支。prepare 要求初始 ECHILD、单线程、既有 SIGCHLD/namespace 条件。
2. Owner 对自己创建的 leader 使用 WNOWAIT 观察，保留未 reap 的身份；验证自己的 group/session 后最多一次 group signal，再以真正 Popen.wait(timeout=5) 获取退出码。
3. group、wait、adopted 三步各自独立 try。前一步异常不会直接跳过后两步，真实 child code 和 cleanup 结果按实际返回记录。
4. parent emit 将日志错误锁存在 io_errors，不抛入 Owner 回调，从而避免日志 I/O 先阻断回收。journal 最后的 flush/fsync/close 也纳入失败状态。
5. 整体通过必须有真实 child exit0、timed_out=False、后代 complete=true/final_waitid=ECHILD/observed=[]、无错误和日志异常；源码首末相同、子 manifest 全成员相等、完整三 seed/33 c/0BP/0optimizer/4443389952 MAC 门同时满足。
6. 600 秒是 leader wait 窗口，后续 leader wait 与 ECHILD 检查各独立 5 秒。H 的 660 秒是另一个上游限制，不能把 600+5+5 宣称为所有文件 I/O 的绝对上限。旧 Owner 的逃组/未确认子进程范围不因本次复用而扩大。

## 失败与产物解释

child setup、scientific run、末尾身份检查分别进入失败记录。模型 fit 内失败保留该 fit 的已有数组/证据；早于内层 try 的 mkdir/open/setup 失败由 child stderr、parent 实际 wait 与上游 H 原件承接，不承诺所有失败都有内层 RESULT。

parent 在清理后才复核子结果与全量文件 manifest。内层缺件、非零退出、非正常 cleanup 或来源漂移均不能通过。output_complete 表示记录到的退出/空子进程/日志关闭条件，passed 另要求完整科学通过；二者不可混写。

最终 RESULT/MANIFEST 的写入或 close 仍可能失败，此时必须以外部真实非零退出判整体失败，不能仅看先前形成的内部 passed。原 stdin/argv、H start/status/read、stdout/stderr 与双 EOF 仍须外部保存；本次没有伪造这些尚未观察的执行证据。

## 费用与继承范围

成本沿用已审科学 V2：body、actor_actual、actor_audit 分开，三 seed 合计 4443389952 MAC。根即将完成的协议 V2应保留这一新增审计费用，不能沿用旧单 actor 版本总数。源码身份清单及本审阅不替代实际 ledger、P/q 全候选数组或零 baseline 的实际验收。
