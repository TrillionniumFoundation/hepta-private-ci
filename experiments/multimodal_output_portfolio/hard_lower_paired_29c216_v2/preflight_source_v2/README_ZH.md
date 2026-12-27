# Paired V2 的只读 host 预飞

本包绑定已冻结 paired V2 MF `aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe`。它只定位实际执行前的旧文件、环境、安装库存和资源缺项；作者没有执行probe、H、Git、云CLI、候选、模型、codec、native、梯度或评分。V1 MF04e7f1cc及B01/B02 HOLD完整保留，未冻的V1预飞草稿也保留，不冒称运行过。

## 27件原外部依赖

`metadata/ROG_DEPENDENCY_PLAN.json`逐项给绝对ROG路径、bytes、SHA与原metadata字段：3个环境文件、1个native binary、3个NPZ、16个旧公开观察/F32、1个历史公开输入准备收据、3个既有监督导出，共38,656,506字节。NPZ只完整哈希，不加载数组；公开payload/F32不解码。

必须核历史 `ROOT_PUBLIC_INPUT_REVIEW.original.json`：原mm4_inputs准入实际会打开它，不能只搬16公开文件。相反CHECKPOINT_METADATA里的admission_report是溯源引用，saved_checkpoint.load不打开它；本probe不额外读取该报告。

三个旧导出位于 `/home/qian-qi/work/ndu-supervised-once-readback-93254713-20261227-v1/`：EXPOSED_TARGET_RETURN.json 239459B、FIXED_TERMINAL_DEFINITION.json 535228B、RESULT.json 3212B，共777899B。它们的完整哈希也是真实operator preparation读取，不能说整个项目target字节读取为0。probe不解析其JSON，不访问原private descriptor/payload源或七视频targets；这些development标签早已暴露。

## 显式模式

- `external`：核27旧依赖、原Python身份、12GiB磁盘门、目的路径存在状态；paired incoming尚未上传也可进行。
- `before-install`：再核新ZIP/installer两件及ZIP全部187成员EOF/CRC/SHA；安装目的/报告目录必须尚不存在；只检查，不安装。
- `installed`：再核上述两件、安装全187成员与无额外文件，原字保存实际installer RESULT，核187成员/93AST及V2MF；只检查，不启动科学。

三模式不是自动矩阵。根选当前需要的一种，每种都只能写固定全新输出目录，脚本没有自动重试。原 `first_paired_v1` 若已存在即拒绝，不能据新key推断旧科学未发生。root review与run binding只看路径是否存在，不把它们当授权。

## 根的准备输入

本预飞目录拟为 `/home/qian-qi/work/ndu-hard-lower-readonly-preflight-29c21622-20261227-v2`。根create-only放入本MF所有payload与MF，再用对应NORMAL_PREFLIGHT模板填真实本包MF。保存完整REQUEST/START/STATUS/LOGS以及RESULT/INDEX，不能只信stdout摘要。probe只写自己的新输出目录，所有旧文件只读。

paired新根为 `/home/qian-qi/work/ndu-hard-lower-paired-29c21622-20261227-v2`，incoming的SOURCE_ONLY.zip与prepare_install.py精确原字来自V2。`PAIRED_SOURCE_INSTALL.proposed.json`已填真实V2 ZIP/MF值，仍是提案不是actual request。其installer仅source-only create/回读/AST；根须等独立V2 delta审阅、发布和实际准入再科学START。

## 边界和失败

每个文件先保存请求，再最多一次打开做全SHA；所有独立缺项保留，首错单列，不对同一路径重试。文件失败的read计数保留；超时/内存错误立即停。本probe输出新目录及每个报告均先file/parent directory fsync，再全字节回读。硬kill/ENOSPC/fsync错误不能保证cleanup完整；无完整正常返回不得记通过。

上限work50s+cleanup10s、CPU40/45s、AS256MiB、每文件16MiB、被探测文件总读取128MiB、报告8MiB、normal90s；本包源码另有8MiB门。全部是上限，不是耗用测量或完成保证。当前探测的低资源限制不能证明未来paired高hard继承；科学入口必须再次核原资源。

probe passed只表示当时这些只读检查通过，不代表候选资格、收益、root授权、云资源所有权或完整OS哈希。NumPy实际version不通过import探测，而由原两文件SHA绑定并留待原runtime检查。未来真正paired仍需原Python3.14.4/NumPy2.3.5/native、3800s normal/3GiB cgroup/12GiB空闲盘；两臂数学资源和返回上限不能缩减。
