# Range-normalized local reference: frozen preparation

本目录是归一化方法的独立本地对照入口。数学源固定为 Git 2267e181a0b785b4f0744753f925716e16a546b9；原 raw-constraint 本地入口 f885155e775ac2e338f4b4233aaec44c1981d540 与其实际输出不修改。

入口固定 CPython 3.12.16/Linux、绝对 Python 路径及 -I -S -B -u；沿原单进程 CPU45/46s、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、affinity1、nice>=15、自身alarm58s与工作CPU32s/wall45s。没有子进程、外部watchdog或cgroup总量承诺。

入口只在原数学模块 cohort 的 callable 绑定外加227次进入上限。原函数正文和传入参数不变；第228次在进入原函数前失败。计数为18次方向梯度比较、3次初始profile、194次两条97-iterate轨迹、12次已选候选后验，共227。192次Adam、6144次dual-row更新、16次中心差分和144次整数节点分配不增加。失败前缀区分调用进入计数与原模块计数；仅完整成功要求两者同为227。

数学方法使用完整73叶support的精确范围s=maxQ-minQ，对(Q-kappa)/s先有理中心化再转float；constant行精确可行并停用。原raw质量门、support证明、1e-10门、事前两profile和选择顺序不改。raw等效dual cap为128/s，raw等效residual步为4/s^2；这不是旧优化轨迹的等价重放。

CONTRACT.json 是入口实际读取的输入合同；PROCESS.json 保留事前提案。入口逐原字绑定数学源、合同、旧同一ZIP，并在结束时重读。五件输出全部保存，单件1MiB、合计3MiB。模板没有调用cloud main或admit_environment，不伪造Colab attestation；同Python与资源配方并不证明完整硬件/libm相同。

作者只准备文本、JSON、SHA及精确字面差分，没有AST/import/执行入口或优化器。ROOT后来按独立正常载体执行的事实和五件实际结果另行保存；此准备索引不会覆盖它们，也不把PROCESS提案冒称实际载体记录。原目录内entry/contract/math source/actual已经冻结。任何后继Torch或采用门均独立，不能由本地训练完成推出。
