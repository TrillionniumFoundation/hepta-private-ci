# Copy15 部署闭包 v1r1：显式项目源码加载

本修订只处理 v1 首次导入的缓存探测错误，尚未运行新的安装、导入或模型。133 份原项目文件仍为 941,171 字节，全部逐字继承固定 025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d 来源及原 SOURCE_FREEZE_V2 清单；原 Copy15 的负效用、实际运行结果和模型参数均不修改。

## 已发生的失败与新的边界

旧作业 1a2c7508fde-49c7-233f4 的 Torch 2.9.1+cpu 导入成功，但第一个项目包的标准 SourceFileLoader 尝试读取不存在的 __pycache__/__init__.cpython-312.pyc。Python 的 -B 只禁止写入 bytecode cache；旧审计钩子对该未列入冻结清单的读取抛出 RuntimeError，截断了通常的源码回退。旧作业因此失败，完成项目模块数、项目元数据函数调用数、模型调用数均为零，完整 15 成员失败档以及正常请求、终态、日志和根核验原文在本交付 provenance/failed_import_v1 中保存。新身份不追认旧结果。

## 最小实现

controls/IMPORT_ONLY_CHILD.py 在已核原 Torch 版本后安装一个只处理项目路径的临时 finder。它使用原 PathFinder 与原 sys.path 完成名称和包搜索；只有 resolve 后恰位于这 133 份冻结来源的 .py 文件、且原 spec 是 SourceFileLoader 时，才替换为 ExactSourceLoader。包的 spec 和 submodule_search_locations 保持不变。

ExactSourceLoader.get_code 直接通过原 closure_io.read 完整读取冻结源码，逐文件核 size、SHA256、EOF、fd/path 前后 token，然后调用继承的 source_to_code 编译同一原始字节和同一 filename。它不调用带缓存探测的原 get_code，不读取项目 pyc，不为缓存路径增加白名单。未知读取、私有模型/输入、账本、网络、子进程和原项目函数调用限制全部保留。

已安装的 Python/Torch 运行库 loader 不替换，原运行库路径读取规则也不改变。此处“源码加载”专指冻结项目，不宣称整个 Python/Torch 进程完全没有运行库 bytecode 或共享库初始化。临时 finder 在 finally 中按对象身份移除，不替换其他已存在 finder。

全部间接加载的项目 alias 也必须使用这个 loader，且仍必须指向原锁定 .py 文件。新 IMPORT_RESULT 增加每个原 .py 的完整 pin 与编译次数；父控制器独立核恰为全部 119 个原路径、正整数次数、完整 pin 和 finder 生命周期。编译次数不冒充模型执行次数。原 119 模块、61 callable signatures、五个允许的导入期元数据 helper 与全部零科学字段仍是独立门。

## 变更与原字保持

四个 control 的前像全部保存。COPY_SOURCE_REPO.py 原字保持；closure_io.py 仅变 PROFILE；IMPORT_ONLY_CHILD.py 增加临时 finder/源码 loader 与保存的编译来源；RUN_IMPORT_ONLY.py 只增加新来源字段的严格核验。原 audit、profile 函数和资源/收尾函数的 AST 及原字片段分别核同。所有 133 原件、IMPORT_PLAN、ORIGINAL_SOURCE_LOCK、RESOURCE_CONTRACT、SOURCE_FREEZE_V2 和其余既有来源证据保持原字。完整路径级差分及 AST 元数据验证随交付保存。

新的任务根为 /home/qian-qi/HeptaRuntimeTasks/ndu-copy15-deployment-closure-29c21622-v1r1；安装、导入分别采用独立新 key 和 create-only 输出。默认直接从新的 source_package/source_repo 导入，沿用旧实际中已采用的已安装源码路径，避免再复制同一树。保留原 COPY_SOURCE_REPO 和可选复制模板；执行它不属于本次默认路线。所有旧安装、旧导入输出保持原样。

## 资源与保存

RESOURCE_CONTRACT 原字不变。导入工作 60 秒、收尾 15 秒、绝对 75 秒，外部 normal 90 秒；父 CPU 45/60 秒，子 CPU 30/45 秒；单 CPU、nice 15，子 AS 16 GiB，外部 memory_max 2 GiB，子 stdout/stderr/result 每份最多 2 MiB。原始输出非退款总帽 8 MiB，ZIP_STORED 16 MiB，索引、报告、receipt 各有原固定帽。达到任一门只保留实际前缀并失败，不自动重试。

源码安装复用根已经审过的 create-only 安装器，差分仅为新 ROOT、精确新成员数和展开字节数。仍为 120 秒工作、60 秒关闭、180 秒绝对、normal 210 秒，AS 256 MiB、CPU 30/60 秒、stdin 1 MiB 上限、ZIP 2 MiB/展开 4 MiB、单文件 2 MiB及完整目录和前后回读。安装器不 import 项目函数。新的 metadata、ZIP 和安装 normal 均完整保存，不能只传摘要代替源码。

## 根审阅与实际仍未完成

先全文审三处 control 差分、完整安装器差分及本说明；核新 SOURCE_MANIFEST 和 SOURCE_PACKAGE.zip 后，才可按 NORMAL_INSTALL.json 执行新源码安装。新 ROOT_IMPORT_REVIEW.template.json 五旗标全部 false、passed=false，actual_import_qualification=null。根须核实际安装、原解释器/资源、调用策略和来源，签出精确 review 原字；随后只替换 import normal 的 review SHA 占位值，使用尚未提交的新 key 调用一次。

本交付只做字节、JSON、ZIP、AST 与保存原件关系检查。没有执行任何候选 control、项目模块、checker、Torch、模型、native worker、H 或 Git 写操作。修复针对已证实的 pyc 探测问题，不预称 119 个项目模块已可全部导入；新的实际错误如发生，仍须保存并单独判断。导入即使成功，也不等于原 Copy15 的效用改进、模型质量资格或训练成功。原 guard 是明确的 import-only 功能边界，不声称完整操作系统安全沙箱。
