# V1R1 最小闭包 roster 修复（SOURCE_ONLY）

V1 的 run 53157088861 已在首次 Session.open 以 INDEX_CLOSURE_ROSTER 明确失败，模型/HIA 调用均为零；原证据不改。本目录唯一可执行修改是 pythia_indexed12_hia.py 的名单谓词：337 个平面 .py 加两个精确命名的原 .hepta 资源，全部 339 件原 SHA、ownership/origin/loaded-module 核验仍保留。原 manifest、固定模型/7资产/fixture/generation2/152与88预算均不变。下文上游历史仍指其原实际或 source-only 状态；新运行须另行 Root 准入，不继承旧 run 成功。新准入字段以本目录新 freeze 与 worker map 为准。

# Indexed12 Runtime / Pythia / sealed ELF 联合候选 V1

**SOURCE_ONLY：新增联合 Provider、owner、接口控制与模型组合均未执行。** 没有 H/HIA 服务注册、编译、VM、ELF、模型、下载或安装调用，没有 ref 更新。此前 Native176 / Variable24 / bridge40 的实际记录是输入来源，不是本包联合验收。

## 实际接线与剩余边界

基线是 hepta-runtime@9524d53c1e885dc73cfe247a4ec5753f4298582a 的真实 Worker / Dispatcher / Session / TorchProvider，和35件 Pythia boolean Provider 候选 tree7f89ba18868823880b93212753cb3ba079bcba95。旧 boolean Python/profile 与 session/artifact store 原字节不变；共享 providers.py 仅增加 indexed12 loader 分支，transport.py 仅增加新 retained-budget schema 分支。新 profile 为 pythia14m_indexed12_v1，generation 为规范 u64 十进制字符串 "2"。

新 owning/owner_once.py 在核准入/源码/解释器/7资产后单次 Popen。真实 Dispatcher 保存每条序列化 request/response。loader 核软件、official3类与完整 Hepta closure，重新 pack 并保存 body/trace，严格复制76 checkpoint fields，载入固定12×3×128绝对行。Provider 持 generation lock，同次唯一 body 的 head pre-hook 仅取实际最后hidden调用固定runner，route0..12选父或单份patch；原50304×128 Linear完整继续。raw logits/hidden、Session safetensors、路由、状态证据持久化；finally移除自有hooks并复制恢复全部76字段。锁跨越 Session evidence 与 generation receipt。

这是真实 Python Runtime 接线源码；尚未接入 Rust durable owner held lease /跨进程generation CAS/生产adoption。不能把generation2说成Rust owner代际，也不能把新候选说成部署版本。原closed/UNKNOWN协议保持。

## 固定输入与13完整head身份

模型固定 EleutherAI/pythia-14m@f1545025bb394553a7f4e547db0874886f05ef9c。完整7件 pins 在 profile 和 DEPLOYMENT：

- config/tokenizer/tokenizer_config/原checkpoint。
- 几何6528B，SHA031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d。
- **Native176新候选18432B，SHAb7b9ad7b51183facad448d451d29adc5bbbc4b47ac9f0f72e030af43eded924a**；不是旧65e92…候选。
- 实际Variable24 V2R1 ELF22224B，SHA4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2。

Root单独bridge控制实际40/40（16返回24拒绝）、66严格不交对，generation2 packed body6272B SHAceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac，已发布805bb461b470637aee82de99686868ffa5b88814。新loader每次load仍pack一次并计费。几何原容器的旧24B系数字段只参与来源身份，不用于重新构造新权重。

13种完整head身份在首forward前，将固定三行字节拼入已核25755648B父head并hash全量。无新RNE/solver/matmul。历史实际只独立观察routes0和12；其余11是新字节推导并先落盘，不能称13种都已模型执行。FIXTURES是原Native176 JSON的元数据投影，不分词/不看新结果调题，不是fresh holdout。

## HIA闭包与ABI

桥接 native176_geometry.py / hia_index_wire.py 原字节保持。body=32+12×520，query为512B原F32。generation两u32完整传递。正常0→父、1..12→cell；0x80000000只作query域拒绝→父；其他三个错误拒绝。真实runner先检查64位ABI高字，不截断成正常索引。

固定Hepta@2c9b23acfc4d25293797acc22221b1cf0e3e443c 的完整hepta/*.py共339件5242035B随包保存。manifest76439B SHA50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7。全部原文取得且逐Git blob/bytes/SHA匹配；完整库存不等于全部人工逐行审阅。相关人工审阅集中runner/buffers/mapping/seal/helper环境入口及桥接。

本新独立profile要求所有HEPTA_HIA_*选择项缺省，有值即拒绝；没有改动或绕过主机旧selector。vendor/Hepta须列入input_roots，339文件完整身份/权限和已加载module origins在load、每query前后、close核验；-B禁止pycache。run_native_batch使用固定source与固定ELF，独立子进程sealed映射及readbuf完整检查。本任务没有新context/build/adopt，但未来模型组合确实包含最多88次新ELF调用，不能写成“借旧资格所以native0”。

## 两个明确请求与验收

接口模式 interfaces8：8组9入口，4返回5预期拒绝，仅新role/schema与InterfaceDouble，0pack/ELF/模型，不重跑旧Variable24或bridge40。

模型模式 model152：一次load，12teacher field，64次parent→field配对，四条实际贪心递归各最多3步，一次close。最大152forward/2032positions=88field/1136+64parent/896，最多88真实native query。完整正面必须152/2032/88；早EOS真实停止，不能补齐调用。RPC含open/close最多154，close失败不再尝试第二次。

teacher逐50304维计算精确dyadic margin，门>=1。64保护逐全部F32词比较同进程父/field：全字节相同、hidden相同、maxdiff<=1/5000、argmax相同独立报告。递归用真实argmax；只有实际prefix匹配冻结teacher时检查其预期cell。历史跨环境hash另列，不替代配对门。技术完整而科学不通过时为completed_negative，负面全留。

每个返回的raw logits201216B/hidden512B单独sidecar，Session另存完整safetensors；两套payload最大61325312B，header/元数据另计。没有以journal摘要代替原词表。每返回probe均需完整76恢复验证。Native未知/迟到/source变化/I/O失败都不能科学通过。

## 持久失败与成本的真实边界

真实Dispatcher已有pending/done，新native ledger另存binding、001..088完整前缀pending/终态done。调用前intent持久化，ordinal不重置。完整返回Python object先按原文JSON分块保存再typed检查；对象4MiB cap、接受的native report256KiB。已知失败/迟到done重载继承poison，覆盖“native done已写而外层done尚未写”的窗口。UNKNOWN留下pending，绝不重试。旧H UNKNOWN无访问。

固定runner只返回parsed report、stdout/stderr SHA和墙钟；**不返回原始流字节或逐native wait4 CPU/RSS**。本包原流/独立成本字段是null。hash不是原始日志，整个worker树wait4也不是逐call CPU。若以后要原流必须另审runner/owner改动，不补造。

新owner只有一个worker Popen，subreaper/pidfd清理自有树；无handle保持UNKNOWN，晚终态不算预算成功。源码/输入前后核验、完整terminal inventory后才给technical完成。ENOSPC、硬终止/电源故障可能令receipt缺失，保留可得prefix，不承诺环境任意失效下全量保存。

资源见 RESOURCE_BOUNDS_V1.json。单CPU/nice>=15，owner550s硬alarm，worker350/360CPU、8GiB、480wall；每native1CPU/256MiB/1000ms，原runner5s紧急收尾在总window内。accepted whole worker tree CPU<=450s。Owner自身soft60CPU/soft512MiB；hard ceiling为子进程继承提高到360CPU/8GiB，默认SIGXCPU仍在自身soft60时致命，不能把hard360解释成owner新预算。

一次模型组合有456次全76state观察，显式hash输入25659506688B；152次全restore复制8553168896B；另有load backup/close、13head全hash334823424B、成功路径约180次5.318MB闭包完整检查，以及source/software/input/tensor norm/import工作。全部包含在真实whole budget；这只是路径账本，不是实测速度。不继承旧Native176约26秒。

Runtime每对象1MiB/总128MiB；worker文件16MiB，stdout/stderr各4MiB；整output160MiB，payload最多158MiB，另预留manifest/receipt各1MiB，最多8192files。轮询会发现超限并停止，不声称任意速率IO从不瞬时超限；postterminal仍必须满足完整门。outer raw wait4只加自己实际回收记录，不能再次加内层wait4；RSS是高水位max而非相加。

## 部署与执行前缺口

SOURCE_ONLY源码已改存独立卷 /home/agent/hepta-research-9712401570d1/runtime_pythia_indexed12_provider_v1r1。此前workspace ENOSPC后的旧in_progress/半写文件没有覆盖或删除，不进入本freeze。未来输出同独立卷的新create-only目录，源和输出分开。

Root仍需核定：精确Python3.13.18普通文件路径/bytes/SHA和成功供应来源；7资产canonical现有路径；input_roots、run_id、output_root和authorized=true；实际主机/外层启动路径。模板给预定目标但ready=false，不下载/安装，不把当前3.12解释器作模型环境。正确bootstrap在 EXACT_INVOCATION_V1.json，不能直接 python -I owner_once.py丢失owning模块路径。

此前Colab非任务所有权拒绝、Kaggle401/remote_effect_unknown、H旧UNKNOWN保持原记录。host health不等于provider quota/readiness。任何新实际运行均待Root全审、独立peer与单次准入；此包没有自动提交/计划/ref操作。完成后应立即保全完整raw到Git/Library，独立本地卷也不保证跨重连留存。

## 源码状态与静态准备记录

仅做源码文本/JSON解析、长度/SHA/Git对象计算、元数据fixture投影及新Runtime/owner/validation Python AST语法检查；不import候选、不调用构造器或函数、不decode真实数组。旧35源/339Hepta的来源身份与变更范围分别列在SOURCE_BINDINGS和diff。新接口控制仍未执行。

本包内完整闭包的获取验证、人工源码审阅、旧真实资格、本包未执行状态分别报告，不能互相替代。固定算法、候选、阈值与exposed样本未修改。
