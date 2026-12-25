# 完整 checkpoint 任务的 jieba 来源修复后实际失败

固定科学源为 `5c878bb206630f6e823552dce36a9b33e91d619f`，SOURCE_FREEZE SHA256 为 `1d0c94685c615b73d8249aa1661eb0638bfd99e303f0b09d18d21e293bce4097`。本次唯一 provider 科学任务 `a25aab58-b892-4033-9daa-028157cb3f42` 实际退出 1，执行已停止；控制命令退出 0。没有自动重派、替换账户或恢复旧 UNKNOWN。参见 [ACTUAL_TERMINAL_PROJECTION.json](ACTUAL_TERMINAL_PROJECTION.json)。

## 明确首错与未记录的部分

原 science/RESULT.json 的 traceback 定位到 worker.py:319 的 imports_closure，再到 loaded_closure.py:531：读取 /proc/self/maps 时，一个绝对路径条目以 ` (deleted)` 结尾，触发 `no_deleted_loaded_native_file`。这发生在完整模块循环之后、native ABI 检查之前。外层 `actual_owned_science_not_clean` 是已知 child 退出 1 的汇总，不能替代这一首错。

该 maps 循环在模块诊断 try 之外，尚未保存原始 maps 文本或具体拒绝行。因此该路径、映射权限、设备号和 inode 均没有本次证据，不能断言是 /dev/zero、某个 JIT 文件或某个分发。保存的 imports.modules.json 只描述 Python 模块，不能恢复缺失的内存映射。imports_closure 没有返回，observations=[]；完整加载闭包没有通过。

## 本次实际向前推进的范围

- 已核 22 项源发布身份；10 个固定私有 wheel 的离线安装进程实际退出 0。前置要求计划通过：88 个分发、1269 项要求，导入前再核 81 个 metadata 文件。
- 必需导入记录包含 50 个模块身份，原模型代码导入已返回。T4 的实际 CUDA 设备检查返回；这不等于后续 native ABI 资格通过。
- 模块循环完成，已保存 111 个分发记录、6311 个实际观察文件；15510 是潜在代码文件身份数，不是实际执行文件数。收尾时已知文件身份不变。
- jieba 0.42.1 完整官方 sdist 的 19,214,172 B 与 SHA256 已实际核验；54 个包内代码/数据成员（23 个 Python 源）逐字匹配。构建后的 METADATA/WHEEL/RECORD 仍只作为本地 metadata 核一致性，未冒称官方 wheel，也未声称整个安装历史可信。
- 已保存 pandas 完整 wheel/RECORD、NVIDIA nx-cugraph 精确 wheel、两个 Torch virtual alias、精确 Google namespace 源码角色的原检查结果。各自范围不自动扩大为完整分发或整个运行环境可信。
- no-site 最终记录没有 sitecustomize/usercustomize，未执行候选 .pth；policy violations=[]。原 provider 父进程与安装器的 site 副作用未测量。

## 仍未到达与阴性结果

ABI 阶段、模型构造、完整四 shard 权重流、READY 和文本生成均未到达。actual_requests 与 actual_backbone_forwards 保持原 null；weight_files_written=0，optimizer_updates=0，pre_ready 自有 frontend/neural 计数均为 0。已有 3 次 rapidfuzz native 功能检查和 CUDA 初始化，不能写成“零 native 执行”。本次没有四模态完成或真实生成质量结论。

FunASR 的非选定路径仍保存 51 个导入失败和 7 项未满足的全局要求。它们不是本次 traceback 的首错，选定 required-path 通过也不证明全 FunASR 分发健康。原 stdout 的 torch_complex 提示、stderr 的 pydub SyntaxWarning 均完整保留。

## 资源与费用窗口

loaded-closure 的 199 次 HTTP 响应 body 合计 2,757,541,691 B：100 个 wheel 为 2,734,771,271 B、jieba sdist 为 19,214,172 B、96 个 release JSON 为 3,310,669 B、2 个官方 wheel 索引为 245,579 B。另有 Torch wire 554,620,639 B、10 个私有 wheel 68,938,877 B、8 个公开小资产 10,604,519 B。可相加的已保存 body/下载件大小为 3,391,705,726 B；这不是 checkpoint 流量，也不是包含 TLS/上传/计费的全网络测量。详见 [COST_SCOPE.json](COST_SCOPE.json)。

worker 窗口 178.375773090 s；owned science 窗口 180.631045523 s；外层归档前 192.303181135 s；含归档 201.386444323 s。这些嵌套窗口不能相加，也不构成模型性能。Owner 实际 wait=1，ECHILD，observed=[]，未超时，cleanup errors=[]。正常资源释放由根代理执行，独立观察 H `1a2a51eeacb-d253-166d6` 实际退出 0，phase=released，release_submit_attempts=1。

## 完整原件与公共 core

三份返回产物均以精确长度/SHA 收回。原 evidence.tar.xz 为 3,760,088 B，319 个普通文件合计 25,481,520 B；外层 318 项与 science 255 项清单均独立逐成员核验，集合完全相等。完整归档和全部展开原件保留在原 ROG recovery 根；没有筛除失败、日志或来源。

[ORIGINAL_CORE.tar.xz](ORIGINAL_CORE.tar.xz) 只是完整原件中的固定 31 件原字节核心：原结果、两层清单、bootstrap/summary、模块快照、事件/双流、前置计划及 jieba 来源证明等。其成员见 [ORIGINAL_CORE_MANIFEST.json](ORIGINAL_CORE_MANIFEST.json)，全319件身份见 [ARCHIVE_MEMBERS.json](ARCHIVE_MEMBERS.json)。此包不是完整319件归档的替代；未复制大量依赖源码到 Git。

私有原 H 回包另存；公共投影省略账户邮箱、会话标识、nonce 和能力值。provider stdout 的清单身份与已取 summary 完全相同（649 B）；本轮没有额外独立 fetch stdout，不能将等身份恢复称为另一直接取件。

## 下一步范围

先保留拒绝规则，在新源码中于失败判断前保存有界、完整原始 maps 及具体拒绝行、解析字段、已完成阶段与快照身份；诊断写入失败仍锁存，不能用日志异常吞掉首错。纯离线 maps 解析/保存边界资格须先冻结审阅。没有具体映射身份前，不泛放 /tmp、deleted 文件或设备路径；本报告没有修改源码或派发后继科学任务。

## 固定源码

- [loaded_closure.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c878bb206630f6e823552dce36a9b33e91d619f/research/ndu_completion_20261219/omni_full_checkpoint_distribution_observer_20261222/source/loaded_closure.py)
- [worker.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c878bb206630f6e823552dce36a9b33e91d619f/research/ndu_completion_20261219/omni_full_checkpoint_distribution_observer_20261222/source/worker.py)

本次回收、解包、哈希和保存记录分析均为字节或静态工作；没有再导入候选、运行模型、计算新科学结果或更改既有源码。
