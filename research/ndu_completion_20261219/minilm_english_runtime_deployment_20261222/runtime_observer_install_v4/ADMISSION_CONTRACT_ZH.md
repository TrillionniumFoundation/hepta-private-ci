# MiniLM observer v4：安装准入窄后继

## 范围
本包仅修改四个原 observer Python 文件。新观察根固定为 /home/qian-qi/.cache/ndu-minilm-runtime-observation-282018167c22-v4，沿用 source_v1、transport_v1/AUTH.observe.json、run_v1。旧 v3 observer、install_v3 及所有失败证据保留。部署集合仍为 16 个执行/数据源加一个新 freeze，其中 12 个执行/数据源原字保留；父绑定见 SOURCE_BINDINGS。实际 Python、H、安装或模型均未由本包作者执行。

## 必须同时满足的安装前件
1. Root 明确接受原 v4 安装 H：exit_code=0、complete/durable/terminal/双 EOF 均真；选择唯一 job_id/request_digest。新 H/RESULT/MANIFEST/INSTALLED_TREE/RESOLVED_INPUTS/Root review 实际绑定在初始模板中保持 null，不能把已收到的终态摘要单独当完整准入。
2. 输入固定为原部署根 install_v4 下的四个输出，加同根下 Root 指定 ROOT_REVIEW.json。五件完整 bytes/SHA 及读前/读后 metadata 都保留。RESULT schema 仍为 continued-deployment-result.v1，但必须 execution_revision=4、stage=install、passed=true、所有六 phase complete、错误/cleanup 为空，零推理库导入、训练、forward、重试。
3. 原 v4 SOURCE_FREEZE（2893 B / 85f168e3bd8174d4003f981695c38409168e27dbb1ef08afe13cb2186713d37e）与已批准 AUTH（14490 B / aa66f5613daf946ee175302ce340dd35cb08dff8e2cca41350e965431b3af195）全文读取。原 19 源的首末 pin 集、source_v4/install_v4 路径与预算逐字段相接；无源码父身份替换。
4. v3 安装失败固定绑定为原 FAILED_INSTALL_BINDING.json（2713 B / 9d9ac17c45a9ec74b8714b6d03efe2e849035fd2e3e0f57a10f700833c3b279b）。要求 v4 RESULT 中保留原 H1、tag 错误、commands=0、old_artifacts_after=null、27 对象重核及原失效环境边界。current_venv_absent=true 只表示 v4 安装开始前的现场准入；observer 当前读取实际已安装 venv，不把历史字段当现在不存在。
5. v4 完整 manifest 的每个普通成员均全文 hash/metadata 观测，单件最多 32 MiB、总计最多 128 MiB、成员最多 256。必需 RESULT、INSTALLED_TREE、RESOLVED_INPUTS、WHEEL_CHECKS 和四条命令的 20 个原始对象；这只是必需子集，原 manifest 中其余成员也全部读取，不伪造尚未知的实际文件总数。
6. 20 个 wheel 及原 bootstrap pip 的完整 archive 检查均完成。WHEEL_CHECKS 原件与 RESULT 内嵌对象完全同；20 个 filename atomic tag 集与展开后的 WHEEL tag 集逐项等同，各自实际 runtime tag 交集非空，bootstrap 同规则。它消费原 v4 已完成检查，不新增 packaging/ORT 导入或标签转换执行。

## 原四 Owner 与完整日志接合
顺序必须恰为 bootstrap_private_venv、offline_install_fixed_wheels、offline_pip_check、installed_distribution_inventory。每条原 receipt 与 RESULT 内嵌 receipt 结构相同且全 pin 相同；原 argv/stdin/全部 stdout/stderr 的长度与 SHA 分别接入 receipt 的真实计数。原 Owner 必须 started/passed/returncode0/wait/ECHILD/group absent/双 EOF、subreaper restored 与 natural complete，first_error/cleanup_error 均空。

argv 逐项固定到 /usr/bin/python3.14 或原 venv_v1/bin/python；pip 仅 --no-index/--no-cache-dir/--no-deps/--only-binary=:all:/--require-hashes/--no-compile 与固定 wheelhouse_v2/requirements-cp314.lock。三个空 stdin、原第四条 versions JSON stdin 精确比对。第四条原 stdout 解码后必须等于 RESULT.installed。没有新增 Owner 或重跑四条安装。

## 原观察行为和费用
原 owned_command.py、observe_numeric.py、recovered_runtime.py、rescore_runtime.py、bootstrap、三份原 English MiniLM 科学代码、模型来源和 wheel 名单均不改。仍是一条观察 Owner、一个原 MiniLMEncoder constructor、零 encode/session.run/forward；constructor 仍会读取模型、创建 tokenizer 与 ORT session，费用真实记录，不能称零数值工作。当前 loaded catalog 的两轮库文件与 maps/模块/线程/CPU 观察不变；未经历的 lazy-loaded 路径仍未知，不能以此提前通过原 13 个科学资格。

H300/work240/final280、child180、4 GiB/CPU100、原 parent3GiB/child256MiB/每 epoch2GiB/aggregate8GiB 读帽、256MiB 新根盘帽、2GiB reserve、全部流和写帽均不增加。新增 manifest 原件、原 producer freeze/AUTH/失败绑定加入 proofs，因此原 read_projection 自动计入 parent 两轮和 child 两轮输入工作；额外输入过大时拒绝，而非绕过已有读帽。完整 manifest 128MiB 是输入结构上界，不是承诺其最大情况一定能通过 child256MiB 预算。新增 source 正文 9157 B，所有读前预算与最终实际 IO 按原机制记录。

## 输出与失败
父 RESULT schema 改为 current-runtime-observation-result.v4；原 child schema、candidate binding 内容/语义不变。既有 create-only 输出、first_error、after 身份、close/manifest/最终 stdout 检查仍生效。必须 H0、完整末端摘要、完整输出 manifest 和完整原件同时被 Root 接受；单独 RESULT.passed 不等于成功。numeric_epoch_admitted 与 future_scientific_13_completed 始终 false。未执行的 observer H、数值结果、当前 catalog、approval 保持 null。

## 静态验证边界
四源相对精确旧文本的补丁 7 hunks、+146/-9，纯 JavaScript 正向和反向逐字相等。没有 Python import/AST/compile、没有候选执行、没有 H/host/网络/模型/normal-ref 写入。本包静审仅说明接合条件可审，不证明新安装原件或未来 loaded epoch 已通过。
