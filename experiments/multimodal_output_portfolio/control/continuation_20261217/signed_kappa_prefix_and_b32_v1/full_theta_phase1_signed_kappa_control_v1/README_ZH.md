# signed κ控制面静态包

本包独立于已冻结22件科学包。stage_only.py与build_requests.py均经ROOT全文静态审阅；作者没有运行它们，没有H、模型、VJP、solver或科学源import。ROOT唯一执行。

## metadata请求生成

ROOT可执行下列纯metadata命令。它读取完整科学DEL与22payload、逐字核SHA/Git身份，再独占创建prepared_stage目录，写出ROOT_STAGE_INPUT.json、ROOT_STAGE_REQUEST.json与PREPARATION.json。它不会提交请求。

```bash
python -I -B /workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_signed_kappa_control_v1/build_requests.py --mode stage --package-dir /workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_signed_kappa_restoration_v1 --output-dir /workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_signed_kappa_control_v1/prepared_stage
```

输出目录必须尚不存在；不覆盖此前失败/成功元数据。生成器固定消费450061B既有源码/元数据；launch阶段另需三份实际文件，各自1MiB帽。生成器不设置科学resource limit、不加载Torch、不读取native数值。其结果只是请求，不能算stage成功。

## ROOT执行stage

stage请求复用原正常H参数形状：desktop的/usr/bin/python3，120秒、100%CPU、512MiB、nice15。嵌入五个完整文件：两新源、INPUT、PROCESS、原binding，共143281B；另十源从旧L2任务按完整SHA复制。总15个staged文件360309B。source与INPUT按完整对象运输，不把69134B驱动拆成独立科学源码。

stage检查完整bank模型消费闭包145件、48条native总158807616B、原checkpoint/bundle/assessment/8 baseline树与独立接收原件。它只读字节、JSON身份和systemctl unit状态，不decode、不import科学源、不训练。bank物理目录有额外文件不等于消费闭包失败。native仍在原任务只读，不复制或重建。

新task和unit必须不存在；文件用exclusive写入并回读。正常stage保存ROOT_STAGE.json与stdout完整SHA。部分失败保留已发生状态，不自动清理重试，不创建actual_one。

## 生成原systemd科学请求

ROOT完整接收真实stage后，再运行同一builder的--mode launch，并提供--stage-receipt/--stage-receipt-sha256、--stage-status/--stage-status-sha256、--stage-stdout/--stage-stdout-sha256。三个文件必须是原实际回执、原完整H terminal wrapper和原stdout正文；不得填预期成功对象。

此模式核正常exit0、durable/untruncated日志、stdout所承诺的完整receipt、15文件身份、native48/bank145以及unit原先不存在。随后只写ROOT_SCIENCE_REQUEST.json与LAUNCH_ADMISSION.json，仍不执行。

请求沿原systemd合同：科学unit真实1GiB cgroup、swap0、100%CPU、CPU0、nice15，180 CPU/240工作wall/250发布wall/255unit上限；外层systemd客户端128MiB、300秒，二者不可混作同一limit。无重试或缩小菜单分支。ROOT须按当前正常API提交一次并保存全部原回执。

## 边界

本包不更新旧Colab UNKNOWN、不绕过private profile、不声称资源已分配。当前已审45 CPU秒/60wall、4MiB单文件/8MiB输入合同不能原样承载native159MB与6.6MB方向，因此保持ROOT明确desktop fallback决策。

所有实际normal/failed stage、scientific job和独立receiver结果由ROOT另存。本静态DEL不包含或预填它们，也不改变科学INPUT、候选菜单、质量门和原负结果。
