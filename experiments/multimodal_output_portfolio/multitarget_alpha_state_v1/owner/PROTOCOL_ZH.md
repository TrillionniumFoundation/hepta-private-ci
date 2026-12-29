# Alpha/z 同 forward 独立资格：一次受界限 ROG owner

状态 SOURCE_ONLY，0 H 派发、0 候选/reference 导入或数值入口。唯一派发者仍是 /root。

精确科学源：2d50d88228c9940edccafc3c32fda6e04d95efdd，620053 B / 8860bd2b46a9d966d878880c9ec13ec8c59a0a8274bae2a5ac1395159c4f5f6c。15源 SOURCE_FREEZE 2510B / ac90198f0f11ab5c2d905698f54f37828322ca68847d9f5beb5c6f057e169cc7。该 source seal 没有改一个字。继承刚成功的多目标 owner b9b83c90a31327b137c6d5b2f907f4a661f3989b，保留完整 template/launcher/CFG before 和三条精确补丁；读写、关闭、监督、归档等全 body 原字保留。

## 唯一入口

新根 /home/qian-qi/ndu-multitarget-alpha-state-282018-v1，key ndu-multitarget-alpha-state-282018-v1，host rog。外层 /usr/bin/python3.14 -I -B，版本必须3.14.4。H600秒 / CPU100 / 2GiB / nice15。原环境和线程变量不变；NumPy2.3.5、SciPy1.16.3 必须已存在，不安装、不fallback。

H_REQUEST.stdin 就是上述完整源包原字，<=原1MiB stdin cap。外层先核整包/30成员/15source+freeze pins，create-only新根与每个文件，读回每份原字和物理metadata；也记录同一解释器/launcher的前后完整身份。此阶段不导入候选或启动模型。只有准备门通过后，恰一 fresh child 调用 launcher；launcher核环境后只 runpy.run_module('alpha_qualify', run_name='__main__', alter_sys=True) 一次。

科学菜单全继承新source：15cases、17AFW、2direct-full、53独立full、19次629顶点、28augmentation（22成功/6指定拒绝），0SLSQP、0新模型F/B，不重旧80/one-hot/H5/多目标资格。保持原256outer/40line/defaultroot/所有FD步长和比较容差；没有数据依赖扩容。

## 时间和监督生命周期

准备绝对45秒；科学480秒从 alpha_qualify.main 的 started 起算，模块前导入由外层600秒总帽覆盖，不能称已计入科学480秒。child观察截止为 min(外层START+535, child_start+490)。若仍活，保存 CHILD_UNFINISHED 和 OBSERVATION_TIMEOUT；同一个外层继续监督到真实child终态或原H600硬帽，不提前退出遗留未跟踪child。没有新session、手动PID kill、换key或自动重派。

正常child终态后，源/launcher/interpreter后验与全产物读取、归档需在外层570秒收口；OUTER_RESULT的最后读写限590秒，原H600继续承担全部进程硬帽。原 first_error/later/cleanup 保留。任何非零、unknown、缺件或比较失败，均不能称科学通过；原存在前缀照样尝试归档。

## 输出、归档和回收

科学端37个固定JSON（原source allowlist，16MiB/件、总96MiB）；外层逐项读取并核语义，不挑正结果。固定allowlist另含child双流、launcher记录、完整原输入source包、SOURCE_FREEZE、可选超时记录。加ARTIFACT_INDEX后，正常成功归档43成员，最多44成员。目录检查仅新result目录，最多37项，额外产物明确失败，不静默漏包。

外层 read640MiB / own-write192MiB / archive128MiB / decoded128MiB 都继承原帽。子进程日志1MiB是终态后的有界全读门，非实时截断器；不把该门说成额外内核磁盘quota。gzip固定单member/mtime0，逐成员SHA/size和整包CRC/解压长度roundtrip；保 source_before/source_after 与 nine-field metadata。没有网络下载或跨任务目录写入。

Root在原H终态 full/durable/双EOF以后，只读回收三个固定路径：

- /home/qian-qi/ndu-multitarget-alpha-state-282018-v1/OUTER_RESULT.json
- /home/qian-qi/ndu-multitarget-alpha-state-282018-v1/ARTIFACT_INDEX.json
- /home/qian-qi/ndu-multitarget-alpha-state-282018-v1/artifacts/ALPHA_STATE_COMPLETE.tar.gz

采用file_info -> expected-version分块binary_read -> file_info，整包hash与全部allowlist成员核同；不重新执行科学来获取结果。request/source/START/terminal/raw双流由Root保存。source AST和本owner AST只作静态语法，不把它们计为新资格通过。
