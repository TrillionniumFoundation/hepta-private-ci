# 固定 wheel 平台标签的原始记录恢复

Native88 V3 的 52 个下载对象和依赖解析器 12 项控制通过，B 在 pydantic-core 2.41.5 的 WHEEL_TAGS 检查退出。旧检查只在相等后记录原始 Tag，故现有失败记录没有实际 Tag 文本，不能将差异原因写成已经观察到的事实。

本次只读诊断沿用已冻结锁中的唯一 wheel：2,073,164 字节，SHA-256 406bf18d345822d6c21366031003612b9c77b3e29ffdb0f612367352aab7d586。一个 HTTP GET、零重试、零重定向；读取上限 2,073,165 字节；下载失败前缀原样保留。完整 wheel 仅作为 ZIP 数据读取，读取完整 WHEEL/METADATA 两个成员并保存原始字节，其他成员不提取、不加载、不安装。

任务使用新命名空间和单次 push，固定 expected-before。脚本源码、锁和 admission 分别绑定 SHA。平台提供的 python3 仅运行标准库元数据读取，实际版本记录；它不替代科学实验固定的 CPython 3.13.18。资源为单亲和 CPU、nice15、CPU5/7秒、墙时60秒、AS128MiB、单文件3MiB、FD64；Actions job5分钟含checkout/upload。完整工作流 CPU/RSS 未知。

本地仅进行了源码 AST 和 YAML 检查，0 HTTP/0 wheel execution/0 model。实际执行由本次 Git 推送的新 workflow 完成，失败和成功制品都保留。诊断不改变原科学参数、已知负面实验、旧 UNKNOWN 或任何模型权重。

来源：固定源码中的原始 wheel 锁；Python Packaging 官方 wheel-format 和 platform-tag 规范。检查结论以返回的原始 WHEEL 内容为准。
