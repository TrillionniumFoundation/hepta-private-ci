# 上游 run_cpu 故障取证修复：只读独立审阅

**结论：在本次6提交、26路径的实际差分内，未发现必须阻塞集成的新问题。** 本审阅没有重跑17夹具、八个科学入口、模型、原生内核或Rust命令，也没有移动Git refs。

审阅基线为 `0994c51b266e705eb1a9a6b07e2168c19358c9ea`，目标为 `32d2a1fe6bc3df3c00d387a9cafff9a6657791dd`。26路径只有 `tools/hcsn/qualification_20261229/run_cpu.py` 修改既有生产代码，其余25路径是新增证据。已读取全部内容并核对26项实际Git blob；publication manifest的25行加manifest自身与实际差分完全对应。六个发布分组的路径和提交消息与真实线性父链一致。

## 实际实现

- `run_cpu.py` 第50–55行逐项记录源身份与失败路径；此前hash comprehension遇异常会失去整个赋值结果。
- 第90–125行先建立失败section，stdout/stderr直接写二进制文件；timeout、spawn、JSON解析及receipt异常均保留当前证据。可独立继续的后续section继续执行，最终结果仍失败。缺失、非对象、NaN和指数溢出结果不会把坏payload放入SUMMARY。
- 第60–76行直接写Torch日志，runner异常后由文件上下文关闭并保留已写内容。
- 第145–170行的外层finally尝试保存进度；同目录临时文件经过flush/fsync后替换SUMMARY。保存再次失败且已有原异常时，保留原异常。拒绝或失败不会获得成功退出码。
- AST核对确认27个源路径、7个子进程顺序、2个CLI参数、180秒timeout、Torch四测试门、42/41/1550/195计数及renewal receipt条件未改。实际 `renewal_inputs.py` 也与保留原件字节一致。

## 17项夹具和身份链

生产候选为9,176 bytes，SHA256 `0432f6a12e070219bf42f56504ed99c9d5855d3d00b93d0212a259ff3c041dae`，Git blob `6987910c5f682c3d5e8acffcccdf6821e3bfd7ad`。原准备基线0b3bc11b与集成基线0994c51b中的旧文件均是同一原blob `3059b6d04504cf6063a60d76027182a98408ce32`；没有把旧候选覆盖到已变化的生产源。

17个fixture方法、原stderr的17个ok、原RESULT中的方法集合完全一致。候选的8项冻结源在原运行前后以及现发布版本均匹配。fixture只是标准库toy与显式科学模块桩；实际数值通过标准没有用这些桩代替。

另外只读查询了原H任务 `1a2c42ffb70-49c7-1b291` 的status和stdout，没有新建进程。权威状态与已发布对象一致，为succeeded/exit0；原576-byte外层stdout指向同一6,556-byte RESULT，SHA256 `82da05b5ecb55226377382a9673983251dc3c33f74e6ee9865917e0182323057`。该链独立核对了fixture执行身份，没有只依靠仓库内自述passed字段。

集成回执18个命令均exit0；保留的just fmt日志hash匹配回执，唯一修改的已跟踪文件仍是目标run_cpu，formatter未改变候选。审阅只核对原回执，未重跑formatter。原审阅patch与实际集成diff在去除Git hunk header附带的函数名标签后，坐标及所有行内容均等于实际旧/新源差分。

## 局限与兼容性

这证明的是已列Python异常和toy子进程路径的故障取证，不能当作八入口的新科学资格、训练、HIA或RSI结果。原夹具是需显式 `--candidate` 的研究命令，未声明已接入自动CI回归。

直接子进程timeout仍不是后代进程树静止保证；未flush的用户态缓冲、目录建立失败、模块导入前失败、不可写介质及任意断电均不在完整SUMMARY保证内。临时文件fsync不等于目录级掉电保证。协议已明确这些限制。

还有一处可见输出差异：preflight拒绝时，旧版stdout打印完整report，新版保存INPUT_PREFLIGHT/SUMMARY后打印简要metadata及sections。CLI参数和非零退出保持，但本次17项没有断言这一stdout格式；依赖拒绝路径stdout的外部消费者应检查兼容性。它不影响已核对的文件证据合同。

详细静态字节/AST核对见 `STATIC_CHECKS.json`；原H任务的只读复核见 `LIVE_RECEIPT_RECHECK.json`。
