# 固定 HIA 资格的有限 Colab 封装

冻结资格源码 SHA：4fdbbb2b34e1902e84822637f49d905e086f6f416755187bccc5d39fcf8829ef。原八个源码文件保持不变；本目录只封装它们和原 HIA build 必需的13个文件，既有 library SHA c8635ebdb6339ee380c46cce1d9aaabe6cb3391d7a8f17ea5f25135168f9c730，不编译、不训练。

PAYLOAD.zip 59511 B，SHA 316e2a31f6c12ad69b9fa960feeb4f0362a445eef4e7a9272121480db3e2b234，22成员（8 source+13 build+独立清单），解压总188414 B。driver先核整个ZIP、逐成员pin、安全路径、资格freeze，才展开。

原云数据仅从实际旧 CAPSULE_RESULT 所记目录读取：
/content/hepta_jobs/49867612-9f47-4753-984e-59ed42e7958a/work/learned_gate_capsule_run_v1。
archive里旧前缀run不是云上的目录名。先核原 source freeze、科学 MANIFEST、独立 VERIFICATION、旧内层 CAPSULE_RESULT，再逐字复制439个有pin原件为本次独立只读snapshot。缺失或不符即停止并归档已获得原件，禁止重生成旧数据。

三个独立子进程：prepare_inputs.py → run_native.py（唯一native pass）→ verify_native_saved.py。前阶段真实 MANIFEST 的 SHA 进入后阶段显式CLI，不依赖notebook变量；共同科学预算180秒，外层worker建议300秒。原生失败时不调用verifier、不重试。每个实际子进程保留真实returncode/wait4 CPU/RSS/wall、stdout/stderr；driver与source准备/归档时间另外计。driver RSS是当前Python进程终身高水位，不宣称capsule独占内存。

新工作目录在原始cwd下create-only：learned_gate_hia_capsule_run_v1。无论科学成功失败，finally尽量封存source、原build、原输入snapshot、日志、原始before/after、partial结果及内层CAPSULE_RESULT。固定可fetch artifact在**原始cwd根目录**：learned-gate-hia-evidence.tar.gz。归档不含自己，另有逐成员sha/bytes清单与外层CAPSULE_RESULT，cap128 MiB。

本次1536项是合法数值域的固定观测资格，不意味着真事件分类都正确；没有新增专设拒绝案例。unexpected rejection保留完整after后FAIL，原driver没有专门核拒绝output==before，所以本次PASS不新增“拒绝零写已验证”结论。旧通用kernel的拒绝资格是独立旧证据。该限定写入每次封装的REVIEW_SCOPE.json，不改八个原冻结文件。

源准备时只做AST、字节及ZIP核验。本目录状态由后续真实云回执确定，不预写云端PASS。CLI账户位置应使用已经核过help的顺序：
/home/qian-qi/.local/bin/hepta-colab-account qiqian --provision-key hepta-cell-8250-gate-proof-cpu-20261221-v1 run submit ...
