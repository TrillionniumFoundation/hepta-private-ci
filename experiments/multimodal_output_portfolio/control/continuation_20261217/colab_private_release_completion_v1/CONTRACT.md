# 固定九件失败前缀的 Colab release completion

1. 原 job `1a2918f56ee-774e-af35` 的正常 failed/exit124、timed_out=false、complete/durable 事实保留；原50秒自alarm失败不改为成功。正常证据 Git `7186921489a80cff0d093be04726158d4e382ca7` 是224,641 UTF-8字节、224,305字符。本版只准备文件 completion，不执行云、probe、模型或ref；ROOT唯一正常H launcher。
2. 新 task 固定 `/home/qian-qi/HeptaRuntimeTasks/ndu-colab-private-release-completion-v1`，SOURCE为同名`.py`，task必须不存在。所有写入 O_EXCL/create-only；不删除、不改已有文件或权限。
3. 先完整读取旧SOURCE 15,071B/SHA d8043d8a…、旧task的INPUT 406,914B/SHA908c8837…。新INPUT去completion扩展并还原旧schema/out_root后的canonical字节必须与旧INPUT完全相等。因此原49产品payload、12 embedded后像、31复用来源、4preimages全部不变。
4. 正常失败terminal原文本内嵌并核bytes/SHA、固定job、failed124、无timeout/自动重试、complete/durable/terminal-confirmed。它是ROOT已取得的正常证据，不是新任务重新查询H或伪造新终态。旧task必须恰含原INPUT一件，不能有receipt/manifest/activation目录。
5. 起始四release根严格只有九件176,568B，恰原copy顺序前九件。每件全字SHA、size、regular单硬链接、私有mode、稳定fstat/lstat均核；任何额外/缺失/变化在创建前拒绝。目录集合是四根及router唯一空`trusted`；旧源码在首文件前创建该子目录，新源重新实查，不以旧文件列表摘要替代目录核。全部目录0700、当前用户所有、禁止symlink。
6. 旧4preimages与31不同复用源仍按完整身份读回；原入口可执行门与job/control/runtime/dispatcher完整闭包函数保持。账号、权限、session、busy、ownership、idempotency、历史release、SDK、依赖和产品guard均不改。
7. 唯一release写循环为`release_rows[9:]`，只create剩余37件，fsync文件/父目录并全字回读。九件只读，开始/末端完整stat相同。随后只在新task的activation_candidates写原字3后像，live入口写入0。
8. 末端重核四根46件/5目录、旧9件、旧SOURCE/INPUT、4preimages/31复用源及本次SOURCE。独立COMPLETION_MANIFEST明列preserved9/created37，保留原失败job。新task最终六件为INPUT副本、3 staged、manifest、receipt；receipt出版后再核其完整namespace。成功须正常exit0且末行complete=true、completion_task_namespace_verified=true；不能只凭出版前receipt.complete采用。末端失败退出非零，原字receipt不重写。
9. 仅按ROOT明确预算增墙钟至自alarm420秒、正常H450秒。原CPU40/41、AS256MiB、FSIZE4MiB、NOFILE64、CORE0保持；请求memory_max256MiB/CPU100%/nice15。单进程，无子进程/网络/产品import。实际cgroup与耗时null，不以RLIMIT或请求替代实际观察。
10. 源逐阶段flush进度，37件逐件创建前/回读后报告。alarm可在write/fsync内结束而无receipt，有限前缀保留；失败不自动重派，不自动放宽九件起始条件。49产品cap16MiB不变；新产品(37+3)≤16MiB−176,568B。新INPUT≤1MiB，manifest/receipt各≤256KiB，最终产品+新metadata cap18,350,080B，新写cap18,173,512B，共43新文件。SOURCE正常create单列。
11. 三live切换仍由ROOT另行审完整closure/新正常终态，并取得新normal file_info的opaque version后用expected_version单独提交。新binding/renderer绑定本completion的SOURCE/INPUT/task/receipt、9+37、原job不重分类；三staged路径改指新task，三payload不变。无自动提交/重试/回滚，三写不是原子事务。
12. 原sunfo CPU私有4KiB probe准备方案不变，不在本任务执行；文件completion成功不等于真实SDK上传、同kernel执行、资源通道或模型实验通过。
13. 只做文本/JSON身份及精确正逆静审，没有installer/renderer/mock/AST功能运行。一次作者逆delta reader误以重复postimage片段全局出现次数为逆放前提，已改用保存的阶段offset精确逆放；未运行候选。workspace满盘期间待发工具未dispatch，已暂停，ROOT移至新卷后既有逻辑路径与字节未改；远端无变化。
