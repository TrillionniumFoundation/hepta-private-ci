# R21 final64：保留原 child 最终词的单次读出修订 v2

## 已知事实与本包状态

本包是可审源码，未调用 H、模型、云、训练或作者 program。R21 的64个梯度候选 C 已冻结，原 final64 只是 PREPARED_NOT_SUBMITTED。根节点同身份协调原preflight得到Python3.14.4/NumPy2.3.5和原 F_started 缺失；随后在声明路径查得六个非空NPZ、三个缓存根、三个源码根及原delta缺失，两个22B空NPZ和5819Breader仍在。缺失是限定路径事实，不是全盘不存在。

旧retained-delta-only草案已单独保全为 96ce3b1fa04c66d335f9ab8954c755916a889dca，状态 NOT_RUN/BLOCKED_NO_DELTA，不把草案当已资格或已执行。当前v2采用根节点明确授权的4583B原public_child.json（blob f7522905…），不伪称取回8057047b…原deltaNPZ。六个原梯度NPZ仍必须完整恢复，否则metadata拒绝；不会训练、重跑公开编辑程序或改选模型。

## 唯一科学入口差分

read_final_original.py是原5819B文本，SHA03712fa7…。read_final_words.py只改开头说明与原delta加载四行，改由child_words.materialize在原parent上写257个既有最终F32 words。该函数核原carrier SHA、固定source/program/parent/child身份、三个固定tensor、唯一合法索引、有限binary32位型；完整parent803975词与child canonical匹配，实际changed_words与changed_values都须等于257，parent保持不变。没有恢复旧delta ZIP布局的声称，也没有生成新的候选身份。

原manifest验证、8个原archive全SHA、8个唯一模型/10个标签、new2568与old1000分区、batch64、K.predict、全部指标和paired_vs_direct、顺序与冻结C选择均保留。reader其余源码在静态差分中逐字确认。预验证会重建一次相同child以便在F门前核全身份；原reader进入后再重建同一257词，不重跑作者程序。成功路径有16个顶层partition K.predict/28544个row-model evaluations，内部decoder/forward微步没有独立计数，不以16冒称全部底层forward。

## 原始F门与执行授权

新root为 /home/qian-qi/wsp_r21_scan_final64_finalwords_20261216_5177_v2，源码source_v2；所有结果在新attempt_v1。旧 final64/F_started.json 是双方原子排他门：原wrapper的new_json和新worker均使用exclusive create。根节点先提供原正式request权威未启动/未提交的管理证据；不能由missing目录替代权威状态。metadata与owner在所有模型动作前优先检查原六个标记。新worker完成所有输入/模型canonical预验证后，在原路径create-only写有新amendment来源的F_started并fsync，随后才运行原F读出。

稳定父目录、无外部删除及原wrapper遵守其exclusive门的条件下，旧原请求与新请求不能同时越过F门。它不证明operator retirement、过去没有任意活动或机器全局静止。创建门之后任何失败/unknown都不允许新key重投，绝不删除/覆盖门或旧历史。根节点仍禁止原正式wrapper的重放；本包不含旧wrapper的下载/replay逻辑。

## 输入与环境闭合

PLAN_TEMPLATE必须绑定真实ROG Python入口、两个当前合法CPU、依赖目录、原source/public缓存或显式新saved_inputs根、8个原archive路径和根管理证据。source完整558 regular文件逐Git blob校验；恢复到新root后拒绝额外源码文件，旧.git和不会消费的__pycache__只跳过目录；独立空bytecode prefix防止加载旧pyc。19公共件/8原archive/4583Bcarrier均按wholebytes/SHA绑定。

admit.py只做metadata、全文件hash和NumPy自身metadata import，不解checkpoint/数组/样本。它记录实际Python ELF、NumPyinit/core、已映射BLAS等完整SHA、配置线程2、附加数值env、CPU、cgroup各祖先与继承limits。没有声称实际threadpool线程数独立测得，也不将新Python3.14/NumPy profile冒称R21原本/opt/codex环境。根节点审核这份真实profile，owner和worker前后精确复核。

metadata budget 1CPU quota、512MiB、CPU20/21、alarm30、H45；科学metadata准入只是合法CPU/磁盘观察，不能把metadata的较低H quota误当后续2CPU科学准入。实际owner再核祖先CPU>=200%、memory>=4GiB、继承RLIMIT不低于所需，然后只降低限制。执行H2CPU/4GiB，worker AS4GiB、CPU2800/2801、FSIZE32MiB，所有上限不足即拒绝，不提升平台hard limit。

## 有界生命周期

owner预检30秒；单worker最多1380秒，分为预验证120、原reader1200、后核60；回收20；owner记录收尾30，总预算1460秒，H外层1500。退出0也须在monotonic观察截止前返回，late0不通过。科学验收时点与最终fsync不是同一个承诺；文件系统卡住、SIGKILL或机器失联可能留不完整原件，不会无条件声称持久成功。

run_owner只启动一个已绑定worker。先验证libc pidfd自检(signal0)、设置/readback subreaper，worker立刻PDEATHSIG并验证原owner PID。正常或失败都会有界reap；只对内核列出的本owner直接/收养后代，在pidfd+PPID+start_ticks重核后SIGKILL，不能把PID-only进程组当跨session回收证明。正常成功要求child返回0、及时、全部reap且无强制清理；其他情况保留失败/unknown。H的外层终止只能辅助限时，不声称覆盖任意外部灾难的所有后代。

## 输出和当前缺口

保留原F_RESULT、raw stdout/stderr、SOURCE/INPUT/model identities、共享F门绑定、COMPLETE、owner资源与启动/回收记录。早期load_plan或mkdir失败可能只有H stdout/stderr，没有内部failure文件；磁盘失败也可能无法写最终receipt，仍需原H身份协调。失败已有partial不删除；完整保全要另行逐件核验，源码不无条件宣称全部字节已保存。

当前没有final64结果或新增model quality结论。此前公开program的无标签grammar forwards可能覆盖old-F输入，且公开test并非新鲜独立holdout；本包保留该曝光声明。原SCANDataset与program不变，但新实际numerical profile须独立记录，不能以过去C/child canonical吻合承诺所有F预测与旧环境逐词相同。
