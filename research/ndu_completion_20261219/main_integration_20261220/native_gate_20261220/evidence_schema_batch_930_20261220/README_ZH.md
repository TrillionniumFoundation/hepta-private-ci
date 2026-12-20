# 930 evidence 准备与原件回收协议

本目录保留准备脚本第二版及其真实前置失败，并冻结第三版。二者只准备已发布的 `930bc64fd0802318c3f744ffb446591d106fbd99` / tree `599eeb73b282b903135d3215c65fcfbe5d2bcaf7`，不构建 helper、不执行测试。第三版在本次发布时尚未执行，930 尚未取得原生资格。

## 改动原因与固定范围

本地工作区在三项 59395 精确回归完整保存并推送之后离线。原准备草稿的 handoff 将完整回收包描述为独立本地工作区副本；该描述不能用于尚未完成的保存。第二版明确改为同一 operator 运行机的私有 artifact 副本，并实际校验其路径、单链接普通文件、0600 权限及完整字节身份。

旧 `448ec787012c2741a5723b1bfcd1bb7668e4579edfb057c713c60a0dcffd62ae` 草稿未执行。第二版的 Git blob 为 `a65bff8bcdee328a11d7a2962c48d7993ac13923`，22,285 个 ASCII 字节；运行机暂存及完整回读报告的 SHA-256 为 `f67249184e6a52d900d0071477363f7b29171bb4a61a2ffc829c16bfd55934cc`。完整第二版和唯一文件类型检查修订均经 root 审阅。该说明不将 operator 副本写成 Library 保存或本地恢复。

## 第二版的实际前置失败与第三版修订

第二版 job `1a293b24265-774e-c7c2` 已真实终态：exit 1，无 timeout、cancel 或重试。原 stderr 为 995 字节，退出件与 witness 绑定一致；stdout 在 process_read 与终态中均为完整逻辑空流，物理空文件回读那次失败另行保留。完整私有恢复包为 12,799 字节、SHA-256 `3b189750e8c2635d3b2a0eb2af24d9ec499fc18b8b85fcf0fab7fd64d7f5aab9`。

错误发生于第二版第 210 行对旧 `target/debug/codex` 的身份读取，返回 `FileNotFoundError`，早于新 artifact 目录创建、pack 导入、checkout、fmt/fix 和所有 step。这次没有进入 930 准备动作。先前 59395 两门末尾确实读到合格 helper，与当前文件已缺失是两个时间点的观测；缺失原因未确定，也不回改先前结果。

第三版 `EVIDENCE_930_PREPARATION_DRIVER_REMOTE_RECOVERY_V3.py` 为 23,580 字节，SHA-256 `42c22e2342ea381596feb511b2ddd750c55a5626f4360b3e37382d7b25506f85`。它只修改格式准备阶段的旧 helper 观测：只有内容读取及随后 lstat 均返回 FileNotFoundError 才记本次缺失；悬空链接、仍存在但无法读取的路径、其他 I/O 错误均不当作缺失。准备前后必须同为缺失，或同为存在且完整身份一致。先前门的 helper 身份单独保留；准备不运行它，后续测试仍必须正常构建并验证准备后源码的新 helper。源码集合、旧门回收、原 formatter/linter、watchdog、测试负载与断言均未放宽。

## 必须已有的实际事实

- 59395 的三项修后回归及容量阶段诊断均有真实终态；结果、exit/witness、完整 stdout/stderr、原源码、overlay、helper 和 observer 后置身份一致。
- 从原工具回收对象保存的完整 bundle 位于原 `prior_artifacts` 目录，保存后已完整读回逐字节比对；handoff 使用 schema `hepta.ndu.completed-59395-gates-handoff.v2`，记录实际路径、bytes、SHA-256、storage kind 和回读确认。
- 脚本现场复核原 runtime 的四件文件、完整长度与终态见证，以及保存的 bundle 实际身份。回读错误沿原任务和原文件身份恢复；不由错误推断任务消失，不改写失败为通过。
- 原未插桩 checkout 在两门结束且回收完成后保持干净的 59395；493 输入与静态 930 清单去掉 evidence 56 件之后逐项一致。

## 唯一准备路径

脚本核对已固定 pack 和 549 输入，正常导入精确 Git 对象并 checkout 930。仅对实际三个修改 Rust 文件执行原 `just fmt`，然后 `just fix -p codex-hepta-evidence` 和最终同范围格式检查。它保存 before/after、完整 binary patch、每个原始退出码及旧 helper 的实际存在状态或身份；没有 retry、reset、clean、信号处理或后台测试。

如果 fmt/fix 改变字节，先审阅完整后像并发布后继提交；不能把脏工作树称作原 930，不能先运行 helper/tests 再补源码身份。后续 helper、evidence 整包和原两项未插桩 objective 用例各自以实际固定源码、549 输入与真实构建回执运行，保持原断言、工作量、durability、watchdog、单线程及零重试。

`STATIC_EXPECTED_SOURCE_MANIFEST_930.json` 是固定 Git blob 推导的 549 项预期输入，104,371 字节、SHA-256 `4d305d62958eedf7149d11c6ab4fca61ca23d2b5467b66aa2cd647f96960e7cb`。它不是原生前置检查结果，也不覆盖全部外部编译器或缓存输入。准备后实际保存的 before/after 和 helper 回执仍须独立取得。

`EVIDENCE_930_GATE_DRIVER.py` 是已审阅的 8,391 字节原脚本，SHA-256 `45f9c587e896602da90c083fcd0bad9db19ba8f17fbd1385f8b5e6375818f9e9`。工作区恢复后，其持久目录中的字节完整保留并再次核对；未使用按记忆重写的候选。它仅允许 evidence 整包与原两个 objective 精确用例这两个选择，核对 549 去重输入、全部 56 个 evidence tracked 路径、合格 helper、原 observer/launcher、锁及前后身份。当前公开该执行门不预填测试结果。

所有私有路径、launch nonce 和完整原始工具对象留在私有回收包；第二版失败及先前门的原件已随实际 Library 第 6 版保存。公开结果另提供声明明确的脱敏表示。本次冻结第三版执行合同，不预填其运行结果。
