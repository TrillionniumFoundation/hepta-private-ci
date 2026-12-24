# 物理端点运行环境的隔离恢复候选

## 1. 本次结论与范围

本包冻结恢复方案和一个可独立审阅的九个固定版本元数据入口。没有运行下载、安装、解释器探测、有限数值资格或模型。本包不修改原 venv、原 gate、原安装记录、原 H127 失败或已发表的科学结果。

原 runtime_v2/venv 已明确缺失。另一套旧 joint venv 的 Python 副本和 NumPy/Torch METADATA 尚在，但包正文与已指定扩展库缺失，不能作为可运行替代。当前可立即推进的路径是：保留已有 NumPy wheel、Torch 前缀和固定系统 pip wheel；由 Root 取得原九个依赖版本的确切 wheel 身份，再在新独占树完成有界下载、离线安装与运行环境资格。

本包只使阶段 A 的源码可审；阶段 B/C 的请求是精确实施边界，尚不是完成的安装器或已授权执行。所有 actual 字段为 null。Root 保持唯一发布与 H 派发者。

## 2. 已直接确认的现场事实

1. 原解释器路径、venv 根、bin、pyvenv.cfg 和 NumPy 目录的读取均得到 Path not found。
2. 原另一套 joint venv/bin/python 是 7477160 B、SHA 52e0a13e…；其 pyvenv.cfg 为 229 B，与旧运行环境的 213 B 配置不同。其 NumPy/Torch METADATA 与原包 SHA 相等，但实际 __init__.py、version.py、NumPy 核心扩展、Torch lib 目录均得到 FileNotFoundError。版本元数据不代替运行库。
3. 原 NumPy wheel 16597350 B、SHA fffe29a1… 完整存在。原 Torch 前缀 103809024 B、SHA 0031a183… 完整存在。原 196260719 B 完整 Torch wheel 在旧 wheels 路径明确不存在。
4. /usr/bin/python3.14 和旧 Python 副本逐字一致。系统 venv 实现和固定 pip-25.1.1 wheel 完整存在。旧 joint venv 的 pip/__main__.py 缺失，因此不能复用原 pip 25.3 进程入口。
5. 原 data.npz、三组 STEP600/actor/generator 共十件全部现存，现时字节数和 SHA 与原 SOURCE_BINDINGS 完全相等；本次只作文件身份读取，没有解码 NPZ。
6. pip wheel cache 的一次目录调用遇到 SSH 会话拒绝。该未知不记作缓存不存在；本方案也不依赖未读缓存。

完整路径、工具返回的 SHA/大小及失败类别保存在 OBSERVATIONS.json；没有保留私有 H envelope 或读取工具控制侧件。

## 3. 固定材料与原安装依据

原 DOWNLOAD_RESULT 固定完整 Torch URL、196260719 B 和 SHA f152f41d…。原 PREFIX 与 RANGES 给出前缀和十二个尾段的各自 SHA，尾部共 92451695 B。新获取只允许这十二个 Range；要求 HTTP 206、精确 Content-Range、总长、identity 编码和各段 SHA，再按偏移拼接并验证完整 wheel SHA。服务器改回 200、重定向、长度/摘要不符或预算耗尽均停止保留 partial；不得自动改成全文件下载或换版本。

NumPy 直接从已核的原 wheel 有界复制到新树，不需网络。新安装工具使用现存 /usr/share/python-wheels/pip-25.1.1-py3-none-any.whl，1468224 B，SHA 2b5bcfb3…。这与另一套旧 joint venv 中残存的 pip-25.3.dist-info 不同，属于明确的新安装工具身份；仅凭残存元数据不能证明历史安装当时的 pip 版本，也不声称旧安装器逐字重用。科学包版本仍固定原 NumPy 2.3.5、Torch 2.14.0+cpu。

原安装 RESULT 与 stdout 明确九个依赖版本和 wheel 文件名，包括 setuptools 84.2.1。系统另有 setuptools 78.1.1 wheel，虽然版本满足部分下限，本方案不以它替换原固定版本。Torch METADATA 的必要依赖是 filelock、typing-extensions、setuptools、sympy、networkx、jinja2、fsspec；mpmath/markupsafe 是原固定传递依赖。可选 extras 不启用。

## 4. 阶段 A：只取得固定依赖的 wheel 身份

resolve_dependency_pins.py 只对 ARTIFACT_PLAN 中九个固定版本各请求一次 PyPI JSON。文件名预先固定，不进行版本搜索、解析或安装。必须唯一匹配预定文件名、bdist_wheel、未 yanked、HTTPS files.pythonhosted.org 原点、整数大小与有效 SHA256。完整原始 JSON 落盘；输出 DEPENDENCY_LOCK 保留来源 JSON pin、Requires-Python 和 Requires-Dist。

预算为 H180 s、程序工作150 s/最后返回170 s、512 MiB、CPU100%。九个响应各最多1 MiB及独立1 B越界探针，已返回网络总量最多9437193 B；输出16 MiB/32件；完整本地读预留128 MiB/160次。无重试、无重定向。首次实际异常与 cleanup 分列，已返回字节包括越界探针；全局 deadline 不作为预期拒绝吞掉。

该阶段仅声明系统解释器与全部候选源码 pin，实际载入模块路径列入结果；不冒称原158文件资格已经覆盖新 urllib/SSL获取路径。依赖来源真实性仍由固定官方 HTTPS 元数据和后续 Root 原文审阅承担。返回的 wheel SHA 尚未在本包预填，Root必须读回与冻结它们之后才允许阶段B。

## 5. 阶段 B：固定 artifact 获取与完整档案验证

输入是阶段A实际 H0/完整持久双EOF、完整 RESULT/LOCK 和 Root审阅后固定的 lock SHA。只获取十二个原Torch尾段和九个已冻结 wheel，合计21个HTTP GET；NumPy与系统pip仅本地复制。九个依赖 wheel 总字节不得超过32 MiB，全部 wheel 压缩包总字节不得超过256 MiB。原有前缀与所有源材料先后完整 SHA 相等。

每个响应先记预留、实际状态、返回字节、partial位置、流关闭与实际摘要；每段只一次。Range请求只接受原固定host/url/offset/length。九个依赖只接受LOCK中确切url/size/SHA。全部ZIP中央目录有界检查：总展开≤2 GiB、成员≤32768、单成员≤512 MiB；拒绝路径穿越、绝对路径、重复成员、符号链接、加密、未知特殊成员。未达上界检查不称完整安装可行。

建议独立 H600 s、工作540 s/最后返回580 s、1 GiB RAM、CPU100%，新树总4 GiB/65536件。此预算是额外恢复成本，不占用或暗改原科学3000 s/2 GiB/4 GiB结果帽。任何失败不切换下载方式或扩大配额。

## 6. 阶段 C：隔离离线安装

新 venv 固定为 ARTIFACT_PLAN.owned_root/venv；只能 create-only 创建。原 venv 和 joint venv 都只读。复用已核系统 venv 入口的语义：/usr/bin/python3.14 -I -B -m venv --without-pip --copies --without-scm-ignore-files NEW_VENV。新目录自然生成的配置、解释器副本、lib64与bin链接都按实际记录，不伪造旧213B配置或旧inode。

pip 从固定本地 wheel 的 zip入口加载，方法沿已读 ensurepip._run_pip 的 runpy加载方式；不用缺失的旧pip，也不在科学环境中增加pip。安装命令固定 --isolated、--no-index、--no-deps、--require-hashes、--only-binary=:all:、--no-cache-dir、--no-compile、--disable-pip-version-check、--no-input，并使用冻结本地wheel清单/requirements。安装期不访问索引、不执行源码构建、不自动补依赖。安装前另核 2×全部展开量+全部archive量+128 MiB≤4 GiB，完整实际新根仍受4 GiB/65536件门约束。临时目录和写入目标均为新独占根；继承pip配置来源必须明确禁用或拒绝，不能靠“离线”推断写入位置。

建议独立 H600 s、工作540 s/最后返回580 s、1 GiB RAM、CPU100%，同4 GiB/65536件完整最终门。全部子进程实际argv、returncode、stdout/stderr和双EOF需保留；UNKNOWN不重放。原pip记录只作历史依据，新pip实际成功与否单独记录。

## 7. 新 runtime 资格与精确源码复用边界

安装成功不直接放行模型。至少先取得完整包来源/RECORD核验及新文件身份，再运行一个固定有界资格入口，且必须完整读回实际H与输出。

可逐字复用：原96字值数学、2048行核验、两角色复制/恢复、Search/首过规则、MAC账、cheap→CE次序、五门、baseline cache与保存复核正文；新pure-interior词表来源还需另外绑定已实际完成的stdlib57API。这些复用不意味着它们在新Torch环境已经执行。

需显式新版本：execution/recovered_runtime.py改成新的runtime epoch验证器；execution/RUNTIME.json和RUNTIME_RECOVERY.json绑定新根/新解释器/自然nlink与新实际恢复H；runtime_extra.py只迁移固定SITE，并重新生成实际703文件身份/启动sys.path。保留旧recovered_runtime与原inode38666273历史，不覆盖旧gate，不使用旧恢复H替代新安装H。若维持这几个现有模块名和接口，gate.py、run_once.py、prepare_identity.py、prelaunch.py、collect_once.py的加载结构可逐字复用；最终仍须逐文件diff确认。

资格明确验证：原Python/libpython及四NumPy、七Torch科学包关键字节；703项原额外来源的对应字节（其中11项RNG迁移路径）；完整新包清单；真实NumPy/Torch入口、版本、PCG64/SeedSequence所在文件、线程1/1、FE_TONEAREST、grad/inference模式及首末身份。链接/mtime/inode按新实际值固定，不造hardlink来伪装旧nlink10。

新的限定库资格可含预声明有限F64位值往返与小型精确库算例；任何此类调用单独计数，不称研究模型或512行结果。若只做import/身份资格，则明确0模型而有限算术语义尚未测试。后继在同一新SOURCE_FREEZE运行原10个状态资格、prelaunch，再由Root决定新的模型试验。原115/12/20与其他旧资格仅保留原覆盖范围，不自动迁移为新runtime整体通过。

## 8. 科学条件不变

新pure-interior是另一个预声明proposal；3seed、同512训练ID、96列顺序、r=1/16、eta=5、epsilon=1/512、原8个k-major步和first-five-gates均不变。原五门通过与固定epsilon后处理仍分列。新runtime恢复不能追认旧失败，也不能据版本相同推定新端点数值或逐输入鲁棒结果相同。

本次没有全新物理结果。旧极薄参考硬裕量与实际pixel/MAC差距仍说明参考可行性本身不足；从两个端点得到的必要余项下界不能当全段上界。完整恢复只移除执行环境阻断，不替代reference→actual桥的实际验收。
