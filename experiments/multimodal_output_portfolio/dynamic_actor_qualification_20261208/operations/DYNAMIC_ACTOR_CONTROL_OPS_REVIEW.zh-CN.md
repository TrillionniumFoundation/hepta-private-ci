# Dynamic actor 16 片运营层独立静审

审查对象为本目录 JSON receipt 中逐字节 pin 的 producer、独立 transport primitives、common、retainer、original-ledger collector、builder 和四份实际 CONFIG。没有调用 provider、Torch、模型或优化器；未重复作者正在运行的 focused file-only fixtures。

## 结论

当前源码未发现阻断。科学九源、四祖先任务、两个独立 estimate、H=3 / cap=8 与原始停止规则保持原封包；本次变更不构成任何实际 native 资格、方差改善或训练收益证据。四项原任务必须分别取得完整留存和原始 provider ledger 准入后，最终 collector 才能标记整个资格完成。

## 逐项核对

1. 独立读取 71257992 模块全部 199 行，并实际以 AST 定位提取 11 个函数，逐函数字节与原 8a64 源一致。新文件仅使用 16 片常量，不修改旧模块、不 monkeypatch，也不调用旧科学 gate。
2. producer、common、retainer、collector 与四个实例 CONFIG 均使用 16 片。实际检查四个原 plan request 的输出集合恰为 16 个 parts 加 3 个 metadata 文件；4 组 request hash 与 OPERATIONS 登记一致。127 MiB archive / 16 保证单片不超过 8 MiB，完整归档保持不变。128 MiB / 32 件门包含全部实际 provider 产物及日志，1 MiB reserve 没有被当作实际计量。附加 provider 文件完整保全并由官方 manifest 绑定。
3. 输入准备新增本次独立的 SIGALRM：480 秒减去 main 起点已耗时间，超时保留下载 partial 与失败 trace；child 启动前清除 alarm，wait 再按同一绝对期限计算。finally 清除并恢复原 signal handler。该实现不保证 provider 强制终止后的远端留存成功；超时或未知不得改报成功，也不得换 key 重跑。
4. 原 study archive、全部 9 源、全部封存输入、原始 base archive、祖先 checkpoint 与压缩 sidecar 在启动前逐身份绑定；新 task 直接使用 pinned immutable HTTPS 输入，没有 private predecessor mount，sidecar file/model identity 不替代 runner 的实际 tensor identity。
5. raw 完整 inventory 遇遍历错误、symlink、hardlink、special file 即拒绝；归档包括完整 inputs、stdout/stderr、所有科学件及失败 prefix。retainer 核每片范围/大小/SHA、完整 archive、每个 raw 成员 hash 与精确集合，并核封存 task。任何多余或缺失 raw 文件不能由摘要替代。
6. 资源复核包含 raw + archive + 全部实际 working 输出，后加 RESULT 与官方 manifest 的实际大小；provider stdout 另计 export，controller cache 两项另计本地留存。2 GiB 是完整留存后的准入上限，不是运行中磁盘配额。retained 全树连同最终 receipt 再次计量。
7. collector 重验四原 source / request / ACK / terminal / 原 submit 事件，四个 accepted kernel/version/input 互异且保持原 key；所有资源、科学 tree、完整 retained set 和原 provider 输出重新核对后才调用新 scientific collector。未解决 UNKNOWN、失败、缺项不能用其他任务顶替。

## 验证范围

本次实际执行仅文件读取、AST、SHA256、11 函数逐字节比较与四份 CONFIG / 请求输出集合检查。作者的运输 fixture 结果应作为其独立原始证据追加；本静审不借用旧 26 片草稿的未执行资格，不预先声称四个云任务已经完成。
