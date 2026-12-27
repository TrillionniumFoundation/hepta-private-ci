# 原 v3 科学入口的独立本地资格：源码审阅

Root 已审阅完整不可变包 `9995d32ab00a72374b9c487b0f6cc3477e9cc8b6`，561389 B，SHA256 `a638761bd6efd7b2295555522774b5de0890cba1d9b72d013c0325af01e76939`。

41 项独立来源接合通过。17 个成员全文、两项补丁双向应用、26 个原始源码与参数文件的 773060 B、272 项原始输入哈希、内联 caller/codec/bootstrap helper、两份完整请求及读取到的原始容器身份均一致。源码层只更换本地身份、生命周期和目录接合；四个 task_rebuild 科学模块保持原字。新 Python driver 包含可审的旧 caller，14 hunk 的实质 caller 改动是 +51/−46。

原 Colab v3 已实际执行，但在 runtime 准入时失败，scientific core_attempts=0。本地运行使用新 root、新进程和独立 runtime 观察，不能冒充 Colab 成功。STATIC_REVIEW.json 的 old_Colab_v3_attempts 字段应读为 old_Colab_v3_core_attempts；旧云任务本身并非没有执行。

允许按保留的原 request 顺序执行一次准备、一次资格。准备必须实际 H0、完整双流、单 driver 两遍全文及 metadata 一致、close 和语法编译计数完整，才进入资格。资格的 H 上限是 600 秒、16 GiB、单 CPU；原科学工作/末尾上限 500/580 秒和原 4096 flow cap 均保持。失败保留原前缀，无自动覆盖或重试。源码冻结时尚无本地科学结果。

原输入只读。产物新建于 `/home/qian-qi/.cache/ndu-task-rebuild-local-282018-v1`。本实验读取保存的共享 head，验证原 64 案例的 task/graph/portfolio 接合；不重新拟合权重、不训练真实多模态生成器。
