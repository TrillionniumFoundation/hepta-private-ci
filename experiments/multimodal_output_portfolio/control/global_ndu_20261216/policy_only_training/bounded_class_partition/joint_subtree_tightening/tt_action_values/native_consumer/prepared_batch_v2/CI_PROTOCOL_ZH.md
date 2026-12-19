# TT prepared batch 的一次性 Actions 计划

## 当前状态

这份协议绑定 `prepared_batch_v2` 的独立候选。它不是执行记录。准备阶段只做 Git 原件读取、JavaScript 文本／JSON／UTF-8／散列比较与未引用 blob 写入，没有执行 Python AST、导入、编译、VM、native、benchmark、H 或 ref 更新。

原 Actions run 50206482207 仍是失败：子进程 SIGXCPU（exit -24），完整 runner 原件表明 CPU 约 20.24 秒；原要求为全部 2304 请求。已经生成的 2069 行前缀不能代替完整成功。新候选不覆盖旧源、旧工作流、旧 RUN 或旧产物。

## 源与执行边界

35 个平铺输入中，原科学数据、HIA/Core、56 个上游原件、冻结 native host 与阶段监督器的身份保持。只替换 consumer 和数学协议，增加固定 canonical bytes 的私有 prepared helper。工厂各完整验证一个标量程序，两变体合计两个准入；每个请求仍调用原 fresh _Machine、完整 175 ticks、真实 native、原完整报告与散列。

`SOURCE_CLOSURE.json` 的 35 输入总量是 1,790,748 字节，加 runner 26,423 字节为 1,817,171，低于原 2 MiB 上限。RUN 共绑定 44 个唯一路径：35 输入，加 runner、closure、CI 入口、原 format bundle、新 CI 协议、合并独审、精确差分、性能边界和工作流。数学 `PROTOCOL_ZH.md` 已在 35 输入内；本文件为外层 CI 协议。

原 `format_source_bundle.json` 必须原样复制到新目录。其 5 个格式化器／AGENTS／工具链原件在实际 checkout 中继续逐项校验。不得根据本准备阶段声称实际 `just fmt` 已成功。

## 唯一激活顺序

1. Root 先提交本目录源、review、闭包、原 format bundle、`WORKFLOW_CANDIDATE.yml` 和 `RUN_CANDIDATE.json`。这两个文件名均不激活工作流。
2. Root 对全部 44 个未来路径与 blob／长度／SHA256 校对；确认格式基线 `c48dc9df0021443679094df8d0fbedfa1fdf134e` 在最终 checkout 的 128 个祖先范围内，不能把旧 head 的祖先距离当作当前观察。
3. Root 将候选工作流的相同字节安装到 `.github/workflows/ndu-tt-prepared-q-native.yml`，此时不提交新 RUN。
4. Root 单独一次提交同字节 RUN 到本目录 `RUN_TT_PREPARED_NATIVE_20261218.json`。该 push 的实际 `github.sha` 为唯一源事件绑定。没有 schedule、manual dispatch 或自动重试。
5. 保存该实际 run／job、日志、ZIP、全请求 JSONL、父子收据、源与产物清单；结果提交不再改触发文件。

## 资源不变

实际环境保持 Ubuntu 24.04、Python 3.12.16、just 1.51.0、原四个 action commit pins、只读 contents、attempt 1、checkout fetch-depth 128。外层 preflight／inventory 各 60 秒，format／native 各 90 秒；job 8 分钟、step 2 分钟不变。

内层保持 wall 60 秒，CPU soft/hard 20/21 秒，父子观测总 CPU 不超过 20 秒，一核、nice 15、AS 256 MiB、CORE 0、单文件与成功产物 8 MiB、JSONL 2 MiB、cleanup 2 秒。没有增加预算、删请求、复用旧 830 行、拼接失败前缀或缓存执行结果。外层 90 秒不放宽内层预算。

## 验收与未决范围

成功仍要求真实完整 2304 native 与 2304 fresh VM，一致的 whole-u64、无损报告重建和精确两次工厂准入；还需实际子进程／进程组退出、父子收据、全输入及输出身份检查和产物预算通过。合并独审覆盖 helper／consumer／协议与 runner／CI／workflow 的源码，具体最终 RUN pin 表须由 root 校对。

本改动仅删除相同固定程序的重复静态验证；没有测得该部分 CPU 占比，也不保证在原 CPU20 内成功。若再失败，保留原失败和完整可恢复材料，不自动加预算或重试。它不构成公共 runtime API 采纳、native refinement 全证明、shared85 可表征性、全局 NDU 最优性或模型训练结果。
