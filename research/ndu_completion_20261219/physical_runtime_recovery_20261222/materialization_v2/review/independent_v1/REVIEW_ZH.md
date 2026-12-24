# C 离线物化 v1 独立源码审阅

## 结论和范围

本版存在一个确定的源记录覆盖缺口 F1，应保留原冻结并在后继源码修复后再派发。其余本次完整阅读范围内未发现第二个确定阻断；这不是实际安装、运行库资格或物理端点通过结论。

完整读取 materialization_review_v1 全 8 件、44,889 字节并核其 7 个 payload；另完整读取 6 个固定依赖、78,173 字节。14 件共 123,062 字节首末全文、大小、SHA256 与版本相同。完整路径和身份在 READ_IDENTITIES.json。源 MF 为 1,199 字节 / 2ff71526ff254269e32499d1373d6d1bfbc083bd962299f2d157adcae4c8a066；两组实际 401、323 行。

仅文本、JSON、字节身份及控制流审阅；没有 import、AST、pip、解包、网络、安装、H、模型、资格或 Git 执行，没有读取 .hepta 控制载荷。未读取尚活动的 complete 结果，未填未来 C/D 实际值。

## F1：原 wheel 脚本 RECORD 行没有核对

recovery_record_check.py 的 validate_records 在 elif script 分支读 original 后，直接 partition、计算允许的 shebang 改写，再将 installed 文件与 pin(expected) 比较；没有 matches(pin(original), digest, size)。

已证明的来源链是整 archive SHA → 原脚本 → 唯一允许的 shebang 变换 → installed 字节，并且 installed RECORD 自身另经 SHA256/长度核验。缺的是改写前 original 与该原 wheel RECORD 行的比较。因此不是无来源脚本安装，也不能推断实际固定 wheel 有坏 RECORD；但协议“所有源 payload 匹配原记录”的无条件覆盖声明尚未落实到 scripts 分支。

最小修订是在 original = member(...) 后、partition 前加 matches(pin(original), digest, size)。使用已读完整 original，不新增读取、解压、网络或安装；新增的 SHA 计算受原脚本 1 MiB 成员上限约束。RECORD 自项空 hash/size 例外保持。Root 和作者已收到 F1；本审不改作者源，不把 v1 标记可执行。

## 来源和两个阶段

前置链固定 B2 v2 complete 源 MF、实际 H 八键、整数 exit 0、完整/持久/终态及双 EOF、RESULT/MANIFEST 和全部 12 archive 名称/bytes/SHA；原计划与已保存依赖锁亦固定。AUTH 的未来 null/false 不能通过。源 publication 正常 ref 核验由 Root 外部负责，不冒充程序在线 Git 验证。

venv 阶段用固定系统 Python；install 必须由新 venv/bin/python 启动，核 executable/prefix/exec_prefix、实际前阶段 H/RESULT/MANIFEST/VENV_FILES、完整 base 身份及空 site。安装集合是 Torch 2.14.0+cpu、NumPy 2.3.5 和原 9 依赖；pip 25.1.1 是第 12 个安装器 archive，不安装入 site。旧 venv 缺失、旧 H127、下载失败和旧 gate 保持。

固定 Python 3.14 venv 源已全文核读。MinimalVenv 只跳过激活脚本；copies、无 system site、无 pip、无 upgrade、无 SCM ignore 均由原参数实现，不触发 ensurepip/额外子解释器。记录全部自然生成 base 文件；唯一允许链接是 lib64→lib，不伪造旧 inode/nlink。

## 离线安装、权限与完整记录

pip 原 wheel 经 runpy 执行，argv/path 在退出路径恢复。CLI 固定 isolated/no-index/no-deps/require-hashes/only-binary/no-cache-dir/no-compile/disable-pip-version-check/no-input/新 prefix；requirements 为本地 file URI 和精确 SHA。PIP_* 只保存键名并移除，配置 /dev/null、TMPDIR 和 tempfile 限新 root/tmp。

audit hook 拒绝网络连接/绑定/名称查询及子进程，限制 Python 可见修改在新 venv、阶段输出和 tmp。可选探测拒绝实际记录；被吞掉的文件修改拒绝仍使阶段失败。协议明确这是 Python 可见边界，未声称 Native 系统沙箱或 pip 全部内部 I/O 被逐次计量。

installed 文件完整库存/SHA 与 installed RECORD 逐行连接：唯一 owner、自项之外 SHA256/长度相等、目标在新 venv 内。完整集合恰为未变 base 与 claimed 文件并集，正好 11 个 dist-info、无 pip。源 METADATA 名字/版本和 pip 报告的 11 项、本地 URL、原 archive SHA 另核。

原 wheel RECORD 覆盖全部非目录成员。普通 payload 与原记录匹配；.data purelib/platlib/data 固定映射，未知 scheme 拒绝。scripts 只允许明示首行重写，但原脚本 RECORD 漏验即 F1。前置 B2 v2 承担档案安全成员/展开量门；本次全文读其源 MF、公共 I/O 和 complete 调用链，没有自行解包 12 档案。

## 预算、首错和末次门

venv H60/工作30/最终50 秒；install H540/工作510/最终530 秒；合计 H600/工作540/最终580 秒。每阶段 1 GiB、CPU100%。完整 recovery root 上限 4 GiB/65,536 项；预先核两倍 ZIP 声明展开量加当前 root 和 128 MiB 余量不超 4 GiB。

每阶段显式校验预预约 4 GiB、131,072 次 read、65,536 次 open；bootstrap 另 2 次/98,306 B。此账仅指显式源码、archive 和 installed 校验读取；pip 内部 I/O 不冒称在其中。阶段元数据 64 MiB/16 项，单文档 32 MiB；安装进程总体仍受真实 H、内存/时间及前后完整库存限制。

消费前预留，已返回字节如实计；close 错误单列并保留主错。输出 create-only、flush/fsync，部分失败保留。成功还需输入/源码末次全 SHA、输出预期集合与身份、完整库存和截止门，stdout flush 后再检查。终末失败写 FINALIZATION_FAILED 并非零；既有 provisional RESULT 不能代替实际 H0/全部终态/双 EOF。bootstrap 未准入时不伪造业务 RESULT。

## 后继边界

C 不 import NumPy/Torch、不构成科学 runtime 资格。新 epoch 的 703 文件映射、真实导入、版本/线程/模式及固定合成资格由 D 后继另做，当前未闭合。端点还须真实 stdlib word 的 66 原件/57 API、原 96 字、精确 p/4、24 槽首过和原五门；旧资格范围与新 actual 来源必须分开。

本报告状态为 source_review_requires_F1_revision。原 v1 保留，后继只需审明示修订及清单/请求，不要求重跑旧科学或放宽原预算。
