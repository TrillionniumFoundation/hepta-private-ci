# 固定 J 的有界全参数纠正实验

状态：可执行候选已注册并完成本地控制逻辑验证；尚未远端部署或运行。原全参数11源、原精度诊断19源和两份既有实验数据保持原样。数学条件与有限精度边界见 THEORY_ZH.md，具体规则以 PROTOCOL.json 为准。

## 固定身份和一次部署

- 新 SOURCE_FREEZE.json：603920f7dc873ca6acf6b6c09d85ed175ce79268755553f51577e2ae6ecd8d4e。
- ZIP：frozen_j_correction_bundle_v1.zip，61,587 bytes，SHA-256 ed8c886aa29c25452972660df980f919f28d9ccf5312f55b1eedc4ceb9b5a988。
- deployment/LAUNCH_ARGV_TEMPLATE.json：aa2785afc38f347836532d1039b754b19700cf4db75fcdc5341fd778c349b68f。
- 本地 ZIP 位于 /tmp/pft_53fa14228509_frozen_j_correction_deployment_v1/。

ZIP包含19个固定源及manifest，共20成员；保留原full_parameter_inverse与calibration_forward兄弟布局，包含原11科学依赖、原manifest、原已审过程组核心。所有源在ML导入前准入；原结果、J各块文件/array SHA、shape、F64 dtype及固定输入在模型加载前准入。

远端仍以 /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219 为根。新包、科学输出、监督输出分别为 frozen_j_correction_bundle_v1、frozen_j_correction_run_v1、frozen_j_correction_supervision_v1。模板给出相互独立的验SHA解包argv和SHA bootstrap启动argv；二者均由外部首次执行，builder没有远端操作。既有目标路径拒绝覆盖，无自动重试。

## 三个固定 arm

每arm使用原固定epsilon，初值z=epsilon(1,1)，目标是原grad父值+epsilon。用原完整J和原2×2 K作用于z，原安装接口从同一父F32权重绝对安装全部参数。第一个候选必须复现原系数及完整安装state SHA。之后仅执行z←z+(target−实际inference F)。

每arm最多12点；首次L2残差≤1e-6停止；z的Euclidean范数超过初值两倍、非finite或重复已观测完整state时失败停止。重复state在forward前拒绝，记录先前引用。三个arm固定顺序执行，失败不会触发修改epsilon、阈值、阻尼或方向。成功阈值依据实际F64(target−actual)，不减去模式偏差。

父inference前后各一次，最多38次普通observation operations、76 prompts、9,728 token visits；原loader两次probe另外计数。没有新增reverse AD或JVP。开始和结束以及各点恢复后核完整参数、buffers、grad flags/slots和训练标志。

## 输出和完成语义

主 FROZEN_J_CORRECTION_RESULT.json 保留紧凑全部轨迹；correction/CORRECTION_RESULT.json保留核心完整记录。每点的全词表logits/两个log-prob、逐tensor安装详情分别在 correction/OBSERVATIONS/ 和 correction/INSTALLATION_DETAILS/，主结果按相对路径与SHA引用。

protocol_completed表示三个arm按规则终止并恢复父状态；all_targets_solved表示三个目标均达到原固定阈值。complete要求二者成立。完整执行但未达标返回2，监督器仍读取并记录结果SHA与两个独立状态，不把输出存在当成功。普通异常和超限保留partial；恢复失败终止整次协议。

## 资源、验证与限制

沿用已合格CPU Torch2.13.0+cpu/Transformers4.57.3、4CPU affinity及4 intra-op/1 inter-op。900秒包含preflight和整个launcher+ML过程组；清理最多另4秒。复用原cfe9ab2665204ff7854792c924442dd70e2f9d724e31838f9129ab23f2e60f27监督核心，保留leader至清理后回收。8GiB为每进程AS上限加全组RSS采样，不是hard aggregate cgroup cap。

8项本地检查通过，unittest 0.588秒，外层1.404秒：非线性first-success、真实NumPy RN32 plateau、范数门、12点上限/不伪报成功、异常参数与buffer恢复、nonfinite、精确20成员解包/旧源身份/改源拒绝、source准入后才启动隔离stdlib mock。AST与源码前后身份核验通过；just fmt实际exit0。具体证据在LOCAL_VALIDATION.json/.txt。未运行真实Torch、模型或远端；这些测试不证明模型成功或实际映射收缩。

所有核验、文件读取、固定Gram求解、完整安装、forward、恢复和artifact成本需实际报告。没有新保护/final/test/留出forward；不声称全局最优、历史权重恢复、去中心化或训练加速。

