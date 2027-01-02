# Live held152：顺序模型验收准备 V2

本包提供新的真实模型 fixture runner 与单 worker owner，状态为 **SOURCE_ONLY**。它消费已经发布的 held-generation V2，不修改原 61 件 V1、50 件 V2、24+10 控制或先前 Indexed152 R2 的实际结果。Root 仍是唯一模型准入、调度与分支写入者。

## 本次实际要验证什么

同一冻结模型、同一 generation 2 和同一十二 patch 下，真实 body 每次先产生 hidden，再交给已持有映射的 helper；收到并校验该 query 的完整回复后，才执行原 50304×128 全词表头。四条递归链使用上一轮真实 argmax；提前 EOS、偏离金标和异常都不补齐调用。

正面路径为 12 个 teacher、64 对同进程父/field 保护输出、4×3 个递归输出，共 152 次前向、2032 个输入位置、88 次 native query、1 个 helper。正常负面路径可能只有 144–152 次前向和 80–88 个 query；只有正面全量路径才允许 152/2032/88 的完成表述。

原生回复只是 provisional。每个 probe 的原始输出、evidence、generation receipt 和 durable done 必须保存，完整 76 字段必须恢复；所有 probe 后再显式 seal。只有 helper 的最终 wait4/EOF、V2 的完整流捕获和文件库存、完整 probe custody、父模型最终状态以及真实 seal.done 全部闭合，才可接受 held generation。外层 owner 还要求 worker 终态、输出库存、源/输入前后身份和外部观察到的 exit0。

## 新源码与原件

- source/run_held_fixture152.py：真实 Dispatcher 调用、完整 F32 保存值检查和递归顺序。
- source/model_owner_once.py：唯一 worker、Linux ownership/pidfd/wait4、固定预算、全量失败前缀和最终验收。
- source/acceptance_common.py 与 source/owned_children.py：逐字复用已审依赖。
- source/FIXTURES_V1.json：原 42643 字节 fixture，blob 564e0df9684c3a012769bb3cddbc2bab43ea536a，未调题。
- MODEL152_OWNER_FREEZE_V2.json：五件完整 SHA/长度。
- INPUT_CUSTODY_V2.json：七资产、339 件 Hepta 闭包、原 fixture 与已成功供应器的固定 Git 身份。

本轮只读取源码/JSON 元数据、计算文本身份与 typed-prefix 长度。没有导入 Python、加载数组、运行控制、模型或 ELF；没有恢复旧 UNKNOWN 或重新执行旧实验。全部原件在 Git 中有确切来源，但不把被替换环境中的旧本地路径视作仍然存在。

## 科学门与成本口径

teacher 仍要求全部 12 项原生目标 margin≥1。保护样本先跑当前同进程父模型，再跑 field，比较全部 50304 个保存 logit 和 hidden 的原始字节；同时独立计算完整坐标的精确差值≤1/5000 与 argmax 保持。历史跨环境 hidden/logit hash 漂移另行保留，既不作为当前配对反事实，也不被静默删除。

每次 probe 使用真实完整 head，原引擎逐字段恢复全部 76 个状态。普通完整路径仅引擎就有 459 次全状态观察，另有 loader 校验、源检查、日志和 fsync；不能套用旧 26 秒科学 CPU 估计。现成 candidate 仅按原 bytes 加载；没有新权重构造/RNE，但 native 内部仍执行 Q16 解码、量化与距离计算。

外层 700 秒包含准备、输入/源哈希、前向、done 发布及最终保全；清理共享 705 秒截止。worker CPU 500/550 秒、AS 8 GiB；owner CPU 30/40 秒、AS 512 MiB；一个 CPU、nice≥15。CPU limit 是每进程门，不是 cgroup 总树 CPU 门。whole-worker wait4 已包括它等待的 helper，不能再加 helper CPU；owner prefix 另列且不含导入和自身最后写入。每 query 独立 CPU/RSS 仍 null。

160 MiB 是 owner 输出目录限额；Session store 128 MiB、helper raw 16 MiB 都在其中。完整保存文件库存与流完整性分开。磁盘、进程硬终止、阻塞 fsync、上传或归档失败都可能留下部分原件，不能预称完整结果。最终 receipt 的文件和 stdout 使用同一编码后的字节，外部 exit0 仍是必要条件。

## 真实部署前尚需绑定的内容

Root 已报告新 34 控制执行成功并收齐 222 原件，保存记录审查与六个确切 proof 文件的交接仍在进行。本包模板保持 authorized=false，六个实际 proof pins 为 null；缺失或失败会在模型 Popen 前拒绝。Root 需用完整已验收原件填写这些字段。

原 successful Indexed152 R2 供应代码和锁仍可原样复用：39 个 wheel、CPython source、4 个模型文件合计 44 个网络对象。模型 owner 自身不联网、不安装、不 chmod。geometry、candidate 与 sealed ELF 从固定 Git 原字节供应。真实软件仍严格要求 Python 3.13.18、Torch 2.14.1+cpu 及原版本/类源码门。

新的 Actions 调用必须使用独立 namespace、ADMISSION 和 workflow；不得修改旧 ADMISSION 或 rerun 旧 run。先前 Colab 某个 runtime 的非本任务 ownership 拒绝，以及 Kaggle 的一次 401/UNKNOWN，只是那些请求的历史事实；本轮没有新认证/资源探测，也没有据此宣布 provider 全局不可用。

## 能闭合和仍未闭合的语义

若未来实际通过，本次将验证真实模型 hidden 在线按序进入 held helper、完整 head 输出、probe 证据/恢复与最终 seal.done 组合语义。它不是外部 Rust promotion authority 或多主机权威 lease；当前 RLock、目录 flock 和 generation fencing 都是同一 worker/任务输出范围。现有 old profiles 保留，但 done.counts 对旧 profile 也新增 provider_budget:null，不能声称旧 journal 逐字节不变。

这里的 fixture 已暴露于研发，不能当新鲜泛化测试。没有模型训练、历史任意权重恢复、分布式加速或去中心化性能结论。Root 未作本次新模型准入前，本包不能执行。
