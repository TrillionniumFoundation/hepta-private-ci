# 当前 Colab manage 的 stage provisioning writer 锁闭包复核

## 结论与范围

对当前 manager 委派的三个 stage 入口，新增完整源读取未发现绕过同一 bootstrap.lock 的 provisioning 写入路径。两个可写入口从开始读取原 record 到同步调用及最终 save 全程持 manager.journal.locked()；第三入口及其只读 resolver/observer 链不构造 Journal、mutable Ledger 或调用 provision save。此结论支持容量扫描沿原 manage 协议的锁前提，不是对宿主任意代码、手工文件修改或未来部署的普遍排除。

本轮仅6次 file_info、3次 read_multiple_files；读取6个明确公共源码，0 process_start、0 cloud、0配置或凭据正文、0安装修改。每个全文 bytes/SHA/version 均与首 file_info 相同。跨文件读取并非原子 snapshot；执行时仍须按正常 release 完整 source identity 准入。

目录来自 Root 已保存的真实路由投影，非猜测：
/home/qian-qi/.hepta-colab-releases/readiness-diagnostics-control-29c21622-v2

Root 原 projection H 为 rog/1a2b91ecccf-49c7-fb3，stdout3018 B/SHA91bd95e7262fe5e2298472246d3109d6cfdc3623c0f07e40081c44b3198b92b7，selected_by=current_manage_control。本 agent 没有重跑投影。

## 三入口

### stage_continuation.continue_original_stage

函数在读取 record 之前进入 with manager.journal.locked()；整个 ledger fence、原 release resolution、当前 assignment/kernel 观察、单次 continuation 和 finally provider.close 都在该上下文内。

直接持久写入是 sibling jobs root 中的 continuation intent、iopub JSONL 和 completion，不是 provisioning。路径由固定 bootstrap.parent/jobs 和经过 UUID gate 的 job_id 派生。

一处必须按代码而非注释理解：manager._assignment(dict(record)) 在资源不匹配分支仍可能调用 manager.journal.save(record_copy)。所以不能声称该调用只修改临时 dict。这个间接 save 确实也在外层原 exclusive lock 内，不构成扫描并发漏洞。_observe_kernel(current,assignment) 本身只修改该副本，后续没有 provision save。

### stage_absence_control.retire_original_stage

在 _record、全部观察、两秒间隔、retirement proof 构造、deepcopy 和唯一 manager.journal.save(proposed) 的整个范围都持同一 lock。末尾 load(key) 也仍在锁内。此路径不会让 phase/endpoint 改写逃出扫描使用的互斥协议。

该文件顶部仍有 SOURCE_ONLY/旧 v72 文义，不能据此假定当前 manager 没有入口；实际 main 明确导入并调用它。本复核按当前可调用源码处理，不依赖过时注释。

### stage_control.inspect_account_stage

该入口只用 manager.private_read 读取固定 key 的 provision/profile，随后调用 registered_resolver 和 observer。不构造 Journal/lock，不调用 _assignment/_reconcile/save/private_write。它没有 provisioning 写入，因此无需作为排他 writer 占据锁。

已沿明确 import 取全文的两依赖：
- stage_registered_runner.resolve_for_stage 构造只读 adapter view，没有 Engine、mutable Ledger constructor、run/release；resolver 只读取 source/config/routing/ledger metadata。
- stage_observation.inspect_original_job 用原 read_only_ledger SELECT、固定 claim/archive/status 读请求及 provider.close，不写 provisioning。该入口本身可能涉及官方认证或远端只读操作，但本轮只阅读源码，没有调用。

## resolver 的原 dispatcher 依赖

沿 stage_registered_runner 显式 import 又读 release_dispatcher.py，SHA17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264，与 resolver 固定常量相同。已审实际使用的 _read_file/_parent/_account/_ledger_runner/_routing_envelope/_verify_release 路径：readonly fd、只读 SQLite/query_only、source/hash 检查与纯配置验证，不含 provisioning 写入。模块独立 CLI main 的 execve 不在 resolve_for_stage 调用链，也没有执行。

observer 使用的现有 cached hepta_colab.py 88cd82b7… 源只提供指定只读 ABI 给 view；resolver 正常检查完整 release manifest 的实际源身份及共同 auth/protocol/SDK。这个普通来源检查继续是运行时前件，不能用本报告跳过。

## 容量后继联接

manager68749 B/fc8976… 父文件中的本地 create/reconcile/bind/reconcile_unstarted_absent/_release 已在先前全文源审确认锁。结合三个委派入口，可把“已审当前官方 manage entrypoint 的 provisioning writer 锁闭包”标为完成；仍保留对非合作外部 writer 和部署版本变化的原假设。

新 complete scan 在 bind 原 lock 内、kernel_submit_attempts==0、POST 前全量读所有记录。它不依赖一个旧 writer 不会更新的 generation/index，所以本次审查无需改其他写入路径。既有坏记录、超预算、目录或文件变化继续失败，不能因锁闭包已审而跳过正文。

原候选文档及 SHA 保留。census 的4961b5c1320fd5684a3f6e6d3865bca880a4b73e 应标为正常 commit，不是 blob；这是引用类型更正，不修改已冻结 scanner/test/manager 源。

## 本轮完整 pins

- stage_continuation.py: 12265 B / a0b1fcc278296b05a7ae1ec508b3109e9973ae27292107adee9d9efa79540084; version 66306:36311888:12265:1798291314296005198:1798291314296005198
- stage_absence_control.py: 5690 B / ac1c18256cd09408003351b3b89874d26b1f9b708f3634c58275c87de62ca70f; version 66306:36311886:5690:1798291314279089327:1798291314279089327
- stage_control.py: 4121 B / 8b200043d98b94beb6465bec4b1c4ac10bc1384c47746ece100766c775a5d955; version 66306:36311889:4121:1798291314314424011:1798291314314424011
- stage_registered_runner.py: 10465 B / 4d4a488992efe7c00b37d9471d96525452e6afe0a6633d90e11b74bf0d418cc0; version 66306:36311894:10465:1798291314380421253:1798291314380421253
- stage_observation.py: 10001 B / 80b74b7220da7dd75a63f033fd695d2eab8bd32787c40f516c009ca69cb44825; version 66306:36311891:10001:1798291314345681297:1798291314345681297
- release_dispatcher.py: 31582 B / 17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264; version 66306:36311872:31582:1798291314207590736:1798291314207590736

## 独立实际与本审阅的区别

Root 后续消息报告17例单次 H0，正常提交0636c83c7e13c7437a610d29c3bf298aa4e3da08；这不是本 agent 的执行，本报告没有重复取该实际。Root 已另冻结并启动当前账户 EX+NB 只读扫描，其结果不由此源审预填。

本 agent 的上述9次工具调用只获取公共源码及metadata，没有启动进程、调用云、读取 credential/config 正文或写入安装。没有执行 stage 函数、provider 或新的资格。
