# v6 执行依赖附录：隔离供应已存在的 threadpoolctl

此附录只供应一个纯 Python 执行依赖。科学协议 SHA256 `ea3981b2befb5bf46ccaa443816633bf0468cc3be8c42e09bf357df32fada875`、27 科学文件、host driver `f74ff2c93060dfec708dc3f18e6efa3726f9a5133fad8f455636978d8baf6e49`、方法、种子、预算、选择与测试均保持逐字不变。

## 已观察的资源与缺口

Colab 三账户的正式 readiness 为 AUTH_KEYRING_LOCKED，Kaggle 三账户为 HTTP_ERROR，后续官方诊断具体为 HTTP 401。ROG 曾发生 SSH proxy 连接故障；原只读发现任务 `1a2b29b7963-d253-2fd4f` 仍保留 owner_unknown/空日志，未换 key 重派，亦未启动科学。

连接恢复后的 purpose-built 文件搜索找到了实际旧 3.12 venv，但其真实预检没有 NumPy、SciPy、threadpoolctl。ROG 系统入口 `/usr/bin/python3` 的独立预检 `1a2b2ab118a-d253-2ff28` 已完整成功收尾：Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3、zlib 1.3.1 均已存在；唯一缺少的是 threadpoolctl。该预检在真实 45/46 CPU、1 GiB AS、4 MiB FSIZE、单核、nice15 限额内完成，未读模型、未采 world、未拟合。

本地 ChatGPT 执行环境另做过只读 imports 预检，未启动 local 科学、未产生位置附录执行变体。科学继续使用原 ROG 路线，禁止双重启动。

## 供应来源与许可

使用当前工作区原已安装并用于既有资格的 threadpoolctl 3.6.0，不下载新包。METADATA 声明 Requires-Python >=3.9、BSD-3-Clause，无 Requires-Dist。来源为现存发行目录：

`/opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages/threadpoolctl-3.6.0.dist-info`

完整保留 `threadpoolctl.py`、METADATA、RECORD 和 `licenses/LICENSE`。模块 50,722 B，SHA256 `12fb9526b6a74d2e686b7ec148dc165c3587999b14fa86984aa180e10802400b`。模块、metadata、license 的实际字节均已与发行 RECORD 的 sha256 和长度逐项核验；RECORD 自身按其规范没有自哈希，另由本任务 manifest 固定身份。

这明确是向 ROG 供应现存依赖，不宣称 ROG 之前已经安装。兼容 Python 3.14 尚须供应后实际 import 验证，不能由 Requires-Python 下界推断已通过。

## 隔离执行规则

四文件只写入新的任务目录 `/home/qian-qi/hepta-wsp-e044-v6-deps-20261226`，独占创建、目录0700、文件0600、single-link、逐字读回。保留原系统 Python/NumPy/SciPy，不运行 pip、不修改全局 site-packages、不接触其他进程。只为本任务设置 PYTHONPATH 为该目录。

原 driver 从 os.environ 复制环境，只添加线程变量和 HEPTA_PRIVATE_INPUT_ROOT，不清除 PYTHONPATH。原 stage_entry 只在 sys.path 前面加入已 pin 的科学源码目录；27 文件中没有 threadpoolctl.py，因此不会覆盖所供应模块。依赖预检必须核实际 threadpoolctl.__file__ 等于供应路径、完整文件 hash 等于 manifest、实际 NumPy/SciPy/线程池都能加载且全部 num_threads=1。任何不匹配停止，不降低冻结 runtime() 检查。

执行 authority 加入本附录 Git commit 与依赖 manifest 身份；原三 host pins 保持不变。正式 startup/authority/science 请求在首次派发前绑定这个 PYTHONPATH 和 `/usr/bin/python3`，原 planned science key 仍为 `e044-v6-safe-margin-rog-pipeline-20261226-r1`。在此之前该 key 从未派发，没有变更已执行请求参数。

供应原 key 为 `e044-v6-threadpoolctl-supply-20261226-r1`；兼容性预检原 key 为 `e044-v6-rog-supplied-dependency-preflight-20261226-r1`。供应和预检只是可逆依赖工作，零模型/世界/拟合。正式科学只能在供应逐字核验、真实依赖预检通过、原科学和 host 预注册已回读后派发一次。

## 证据与边界

`DEPENDENCY_MANIFEST.json` 固定来源、四文件、RECORD 核验、唯一目标目录和兼容性待验状态。随后保留供应 receipt、实际 3.14 preflight、更新 authority 和原 job identities。执行前后核依赖字节；报告真实运行来源与版本。

这不是算法修订、额外训练臂或参数搜索，也不授权扩大资源。所有科学子阶段仍保持 45/46 CPU、60 wall、1 GiB AS、4 MiB 单文件和既定总 world 数，失败原样保留，禁止重抽或暗改限制。
