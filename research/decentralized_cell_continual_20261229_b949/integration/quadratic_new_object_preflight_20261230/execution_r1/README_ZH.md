# 新 r1 唯一尝试：18 控制通过，BLAS 线程门拒绝，0 前向 / 0 自然文本 fit

这次 r1 已实际执行并保留失败。它不是自然文本训练通过，也没有产生四 seed 的对比值。正式 execute 的本地 CLI 退出 0 表示返回了原状态；provider 的实际结果是 failed，worker exit 2，完整比较为 false。

## 直接结果

| 项目 | 原件事实 |
|---|---|
| 新 request | b949-quadratic-independent-colab-20261230-r1 |
| 原 plan digest | b2ec2d693109ddb003e47af4d9f6c4c1ae51b70532257abd67c99e7c1cf77ed8 |
| 唯一 execute Runtime job | 1a2ca10fb39-13a23-7e0；原 stdout 17351B，stderr 0 |
| 正常同对象 collect Runtime job | 1a2ca145c89-13a23-838；原 stdout 23830B，stderr 0 |
| Provider adapter job | 1595d95a-0007-4e47-b7ca-84b6ac1d57c9 |
| finite controls | 18/18，原 unittest 日志 0.569s；qualification 子进程 wall 0.809495531s |
| 输入检查 | 两原包的43个成员与先前受控读取一致；科学 worker 的28文件 gate 全匹配 |
| 首错 | run_diagnostic.py:157，IdentityFailure: actual BLAS threads equal two |
| 实际 BLAS | 唯一 OpenBLAS pool 的 num_threads=1；原冻结门要求2 |
| seed preflight / encoder forwards / 自然文本 fit | 0 / 0 / 0 |
| 时长 | worker 9.704839730s；原入口内部完整 supervisor 10.581177161s |
| 收取范围 | 29个请求名中13个实际原件收到，另外16个seed文件未产生；额外父stdout/stderr两日志保留 |
| 释放 | 同 task-owned runtime/kernel 的原服务 release confirmed，phase released，release_submit_attempts=1 |

实际 pool 来自 /usr/local/lib/python3.13/dist-packages/numpy.libs/libscipy_openblas64_-32a4b2a6.so，internal_api=openblas、user_api=blas、version=0.3.31.188.0、architecture=Haswell、threading_layer=pthreads。这里的 version 是 BLAS 库版本，不能写成 NumPy 发行版或 Torch 版本。失败早于完整 environment 字段写入，因此本包不虚构它们的发行版。

## 执行与失败边界

原18控制确实通过，其中有合成数值 fit/solve、窗口/identity 控制及短命子进程控制；它们不是18个自然语言模型实验。随后同一科学子进程的worker先通过28文件 gate、Torch/threadpoolctl 导入及原模块装载路径，在实际BLAS线程检查处拒绝。由冻结源顺序与失败栈可确定已越过这些imports；不把未写入的完整环境记录当已观察版本。

冻结请求仍是 RESULTS.seeds=[2941,2942,2943,2944] 的四个 seed。原 PREFLIGHT 的 seeds=[]、all_four_passed_before_any_quadratic_fit=false；RESULTS 的 runs=[]、quadratic_fit_attempts=0；资源记录 forward_attempts={}、retained_hidden_cache_bytes=0。原 supervisor 的 science_started=true 只是worker派发标记，不能据此说模型前向或拟合已发生。未产文件是四个seed各自的 STATUS、moments、readout、validation，共16个；本次不能补算、重建或填默认值。

worker 以原代码业务错误退出2，非600/570秒耗尽，也没有测得1GiB RSS/128MiB工作文件耗尽。supervisor 泛化错误文字包含 within resource bounds；精确首错必须以worker的 IdentityFailure 原栈为准。实际观察 worker peak RSS=321568768B；RESULTS 中较早阶段的 maximum_rss_bytes 不替代监督器后续峰值。

## 两份原 attestation 的独立核验

hepta-input-attestation.json 绑定真实新 request、plan digest、账户摘要、adapter/job/payload/endpoint/kernel/session、原两包和新manifest；before 与 after 都为 true。对原 after 字段还原为进入科学前的 null，并按原 canonical 编码重算，精确匹配 BOOTSTRAP 的 input_attestation_sha256_at_entry；这不是将完成后的新字节硬当进入时旧摘要。

hepta-process-resources.json 实际记录 Python3.13.18、/usr/bin/python3、CPU550/560、AS16GiB、FSIZE4MiB、NOFILE64、CORE0、affinity[0]、nice15。profile与原plan一致，cgroup_enforced=false，未声称整树聚合CPU/RSS硬上限。原代码两线程要求与观测1线程不相符；单核affinity与此现象的因果关系尚需独立静态/环境分析，不能仅凭相关记录宣布原因已证明。

create/bind/submit/run 四个原效果均confirmed，实际 runtime_submit_attempts=1、kernel_submit_attempts=1、scientific wrapper submit_attempts=1。正常collect确认原结果并取回可用输出，随后释放同一拥有的runtime/kernel；没有手动取消、换账户、修改旧profile或重投旧/新科学。完整owner身份与resource合同见原 EXECUTE/COLLECT stdout。

## 原件与可复核入口

- original_outputs/artifacts/：13份provider实际收取文件，一字不改。
- original_outputs/logs/：父stdout/stderr，保持原字节。
- ORIGINAL_OUTPUTS.zip：本地把上述15个原文件封装的运输ZIP，不冒称provider生成ZIP；13881B，SHA e2a51f282134a5bc3f6e186fe30ebd88dfac85fa9411536295fe44a1d28660fa，展开46019B。
- ORIGINAL_OUTPUT_INDEX.json：每一原文件的字节数、SHA256、Git blob和Runtime文件版本。
- ARTIFACT_ACCEPTANCE_29.json：完整29名逐项接收表。ORIGINAL_BYTES_VERIFIED只表示字节接收，不表示科学成功。
- EXECUTE/COLLECT.stdout.txt、各RUNTIME_STATUS/RECORDS：真实CLI与工具终态，包括失败与释放。
- verify_original_outputs.py、VERIFICATION_EXECUTION.json、原stdout/stderr：一次stdlib原件校验，不导入数值包、不运行模型、不重跑原18控制。
- JOINT_VERIFICATION.json：对provider/raw manifest/15原件/ZIP CRC/科学inventory/两attestation/43member/28file/18controls/0forward/0fit/release的联合检查。

证据完整性检查通过，与科学尝试失败是两个独立结论。没有自然文本验证指标、加速比或BP替代结论。后续环境修复若有实质依据，必须另作明确版本化审查；本 r1 保持终态和原件不变。
