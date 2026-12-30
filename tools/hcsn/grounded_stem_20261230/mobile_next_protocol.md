# Android 14 框架的离线库存任务验收预案

这次验证控制器能否把指定数值写入 Android 控件，让另一进程重新读取持久内容，依靠落盘日志执行撤销，再从第一进程重新打开并核验。只处理实验新建的库存样例。Android 对象由 Robolectric 4.12.2 在 OpenJDK 21 隔离进程中运行，API 34，legacy graphics。当前层级不包括 Android OS、APK 安装、实体屏幕、输入法进程、用户应用、账号或设备测试。

## 冻结方法

- 在正式执行前发布源码和摘要。开发固定种子 8301，仅跑第一组五个计划。正式种子 2039157，六个请求各运行五组，共 30 个计划。前置开发故障单列。正式过程任一异常都记录，停止后余下计划保留在分母中，不以重试替代。要求两个 JVM 都以 JUnit 成功退出。
- 每份表含六个站点的标签、库存和储备。各请求按确定性洗牌，给出已结构化的站点名和整数。一个站点有相同初始库存，误改它后全局总和依然正确。标签为英文。任务执行顺序由宿主规定，未测试语言解析、截图认知或自主规划。
- 正常组实际修改指定库存。错目标组仅将选择器看到的名称改成那个同初值站点，原指令保留在验收端，必须在独立重开后发现错误。去头组将 Android ACT0 读出向量换成零，拒绝不可译码结果。相似名组将请求改成同首词的不存在站点，禁止误转。重名组生成两项同名的有效输入框，必须拒绝。后三组要求无文件变化、不发送任何编辑命令、无成功回执。
- 一次正式运行用两个无头 Java 进程，独立 HOME 和临时目录，唯一共同数据是专用权限 0700 目录内实验自建的 TSV 文件。屏幕含 6 个 EditText 和 2 个 Button。每次重开都重新创建 Activity，从 Android AtomicFile 读取用于生成视图的落盘数据。宿主从真实 View 读取字段标签、坐标、状态和行合计。通过 Activity.dispatchTouchEvent 向候选中心递交 DOWN 和 UP，输入框须实际获得焦点，随后由 InputConnection 提交整数。Save 的点击回调检查恰有一处变化，保存完整表和旧库存。没有该按钮回调不得写入。存储路径是测试程序显式配置的主机临时目录，不依赖 Android 应用沙盒。实验用 seccomp 禁止新建非 Unix 域套接字，CPU 上直接赋权，无用户设备或联网交互。
- 每次选择都按原 pixel_policy.fields 对八个目标生成 14 维整数特征。0.1B 物理主干和 Android 头执行 24 层 F32 前向，输出只有在码本容差内并与独立整数参考逐项一致时才能交给 HIA v9。原权重和分数门槛 190 不变，原胜差 1 作为仅记录的对照。新门控要求胜差至少 16，并用 HIA 的四项全一判据检查规范化标签完全相等、控件类型正确、启用且可点击。八个候选的序号最多差 7，同名同类型等分项无法单靠序号差通过 16。相似名输入不满足完全匹配。失效 Undo 必须因禁用而停手。这里的对照仅指同组候选下旧整数胜差能否提议，不代表原 AndroidControl 全流程或实际误触。
- 写入后先销毁第一进程的 Activity。第二进程新开 Activity 并核验表中每项的值与行合计。Python 独立对照应有文件的每一个字节，包括每行的撤销前值，拒绝遗留中间文件。原请求站点的库存加储备需与整表相符性结论一致，才可让物理回执子代给出相符或不符的状态。错目标组要求总和正确且目标行不符。第二进程通过重新读取日志和按键回调恢复，第一进程再开 Activity 检查视图、整表和日志恢复。再次尝试选择禁用的 Undo 必须停手，恢复后才可接受撤回状态并计算回执链摘要。只验证状态读出，本轮不重新合成语音、图片或动画。撤销是应用自定义的单级日志功能。
- 最低通过条件是 30 项全部满足各组要求，所有预期的 12 次写入、12 次跨进程撤销、6 次真实错目标发现、18 次无写入和 12 次重复撤销抑制均正确，且复核器拒绝六种篡改。每份通过的写入轨迹产生两次实际回执读出。上述计划中重复使用同一批六题，不构成独立用户样本。

## 来源、重建和校验

1. 依 `mobile_next_sources.json` 的相对路径和 SHA-256 在独立目录 SRC 准备源码。以 `hepta/` 开头的路径来自 [Hepta 提交 da1756d](https://github.com/TrillionniumFoundation/Hepta/commit/da1756d9ee9a7b60e6418c8b63ab43edc07a093d)，其他路径来自 [研究仓提交 a33a2f3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a33a2f3dfa2440a3d197b9b30c26792a070e01b9)。源文件和二进制依赖不随本实验分发。Q24 依赖沿用研究仓，只参与模块装载。
2. 主干由原 scale_replay.assigned 直接写入全部 100,824,092 个 F32 参数，按顺序校验主干哈希。旧冷读器额外要求一个历史延时任务的 ACT0 辅助行，故使用预先归档于 scale_results.json 的原字节单独重建它并校验。该行未应用于 Android 或回执推断。开发时在当前 BLAS 上重算此历史行得到 99dc0527…，与归档 5aafd35a… 不同。主干、point 模板、Android 读出和回执子代均要求与各自完整摘要相符，任一不符都停止。实验不宣称跨环境再现辅助编辑。
3. 复现环境为 Linux x86-64，OpenJDK 21 的 java 和 javac、Python 3.12、NumPy 1.26.4、libseccomp.so.2。使用空白工作目录或试验文件所在目录，环境变量 HOME 与 TMPDIR 设为专用临时路径，SRC 和 DEPS 分别指准备好的源码和依赖目录。唯一需要公开下载的步骤是 fetch，35 份 Maven/Google 二进制的源地址、大小和摘要见 mobile_next_jars.json。运行阶段禁网，不连接 ADB。

```sh
sha256sum -c mobile_next_frozen.sha256
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B mobile_next_runtime.py fetch "$DEPS"
python3 -B mobile_next_runtime.py probe "$DEPS"
python3 -B mobile_next_trial.py "$SRC" "$DEPS" --dev > dev.json
python3 -B mobile_next_trial.py "$SRC" "$DEPS" > mobile_next_results.json
python3 -B mobile_next_verify.py mobile_next_results.json
```

复核器核对任务分母、调用计数、候选分数对应的选择和门控、文件摘要、行总和与回执链。引入缺计划、恢复文件错误、虚称正确、禁用位篡改、重名放行与空头投影错误六个负例。独立核验运行时证据仍需要实际重放，摘要自身不证明设备执行或生产资格。
