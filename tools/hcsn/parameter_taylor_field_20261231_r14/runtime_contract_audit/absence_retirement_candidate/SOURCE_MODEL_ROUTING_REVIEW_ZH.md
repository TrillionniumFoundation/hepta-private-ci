# R14 当前缺席退役候选：实际入口隔离的独立静审

本审阅保留 325d08350a779e25d7b0089fd6dd7ace603ce958 中发现的真实接线缺口，并检查 6c0a7d80dd9dc7eb2bf63dc2f84fc27ba5525168 的最小修订。后者在声明的入口范围内修复该缺口；它仍是未部署候选，不能据此判定资源缺席、原科学未运行或原 UNKNOWN 已关闭。

## 原缺口

325d 的新 manager 含有保留分支，但 scoped dispatcher 把所有旧命令交给旧入口。旧 Manager._record 不拒绝新 phase；同 key 的 create、bind、reconcile 可进入旧 _reconcile，随后重写管理状态。只测试新 manager 的方法不能证明正常 CLI 的 future fence。这里发现的是源码路径反例，没有观察到实际覆盖。

## 修订核对

七项顺序字面变换的出现次数均为 1；按它们重建后的完整 dispatcher 与 6c0a 原文件逐字相等。独立读取的保留 parser 接受前置 --provision-key，并对 run 的 key/job 采用原参数规则。新入口扫描原 key/job/request 的整值和 --option=整值，再由该保留 parser 确定账户和 action。精确 sunfo 的 manage/run 入口最终必经 maintenance 拒绝门；在这一路径中没有调用旧 dispatch_plan。

隔离从入口激活起成立，不依据可变 phase 作读后放行决定，因此没有把“先看 phase 再进入旧 manager”的窗口留在该分支。source、policy、config 或 ledger 检查失败时直接拒绝，不回落旧入口。其它请求仍以原 argv 委托原 dispatcher。

三个新维护命令继续要求精确身份与顺序、完整 policy/source/release-map 和 runner 连接。控制 release 仅在内存中选择，全局旧 release-map 不改。独立 policy 明示该隔离，不把隔离本身当成资源缺席证明。

## 尚未证明的执行事实

本次只读静审没有导入候选、执行 AST、运行离线资格、部署入口、访问 provider 或运行科学程序。待资格必须实际经过新 dispatcher 和保留 parser，并覆盖旧命令、等号、前置选项、其他请求和错误身份。

入口激活前已经运行的进程，以及同 UID 直接加载旧模块，不由这项入口修订停止。两份持久 future fence、原 worker 结束、前后证据相等和两次真实 typed 缺席观察仍是单独必要条件。原 R14 历史效果、科学结果和计数继续为 UNKNOWN。
