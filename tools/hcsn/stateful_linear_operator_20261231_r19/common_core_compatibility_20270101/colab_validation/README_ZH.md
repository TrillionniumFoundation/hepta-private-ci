# 新公共核心四组完整面板 Colab 验收

一次独立请求在实际 Colab CPU 运行四个原资格驱动，每个仅一次。当前核心为 `4bdadaf7d96d28bd394470d679a4b672bd54994e881fd859e913ae1baa0513d8`。四组完整检查为 single-cell 3265/3265、rate 753/753、coupled 3216/3216、tree 49755/49755，共 56989/56989。实际输入、结果、CHECKS/CALLS 日志和提供者执行清单均保留原字节。

`science_bundle.tar.gz` 含 44 个冻结数学输入、4 份执行合同/审阅资料及四组全部科学原件和各自 stdout/stderr。`ARCHIVE_MANIFEST.json` 给出每个成员大小与 SHA256；`VERIFICATION.json` 记录完整取回、来源身份、检查/调用日志和进程回收核验；`SCIENTIFIC_SUMMARY.json` 提供四组结果摘要，原始 RESULT 在 `scientific_result/<panel>/RESULT.json`。

实际环境为 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0。原本地冻结输入中的 resource 文字仅为旧的 proposed fallback；这次在执行前另冻 Colab 资源合同，没有改动 44 个已审数学输入。`process_local_cpu` 是提供者进程内部设备标签，实际提供者由 HeptaRuntime 的 Colab 分配/绑定/运行/回收回执确认。

整个套件共用 540 秒科学截止时间，各 child 使用 min(原 540 秒, 全局剩余)。实际全局科学墙时约 37.95 秒，含打包 wrapper 约 38.76 秒。使用 `public-ml-600s-work1g-art32m-v1`，provider 上限 600 秒，未安装依赖，未重复科学调用。全部四个子进程 exit 0 并已回收，提供者确认本次自有 runtime/kernel 已释放一次。

复现应先校验 archive 和成员 hash，再在全新隔离目录运行已冻结 capsule；它只解包固定输入和执行四个固定驱动，输出目录必须不存在。运行仍属于新的科学身份，不得冒充此次原始证据。原 entropy 云请求继续暂停；另一任意先验 UNKNOWN 不由本次结果替代或关闭。

本结果只证明这些原固定有限面板与新版核心兼容，不证明全数值域、精确 elapsed 浮点算术、owner/native 或真实任务效果。旧 34/21/12/21 面板在旧核心上的原结果和历史版本全部独立保留。
