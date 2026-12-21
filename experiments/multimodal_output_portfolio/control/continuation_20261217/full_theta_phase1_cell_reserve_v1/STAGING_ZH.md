# 确定的完整字节运输

根为 /home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-cell-reserve-v1，ROOT唯一执行。固定46个新文件5739916 B：14个normal Git预上传对象4974758 B，32个既有原件只读复制765158 B。另核22个外部原路径33325495 B与完整145件bank1789527 B。

ROOT先建独立根和.transport，按STAGE_PLAN把14个完整UTF8对象正常binary upload至.transport/<git>.utf8，并把完整计划写入.transport/STAGE_PLAN.json。FOCUS_36为3080694 B，不能塞入1MiB stdin或删叶项缩短。stage源码固定计划SHA/bytes。

冻结STAGE_REQUEST的stdin为0、序列化request12433 B；它只做普通字节I/O。所有最终目标先验必须不存在；逐项完整SHA检查后create-only、0600、fsync、全文回读。旧路径仅只读。解释器是唯一允许跟随既有固定symlink的原输入，其实际目标也核完整字节。

名义473读87479139 B，上限1024读/128MiB；10CPU/55wall工作、12CPU/60wall出版、H65、256MiB。这是独立metadata预算，不增加科学180CPU/240wall。ROOT_STAGE必须完整接收；失败保留ROOT_STAGE_FAILURE和真实已写前缀，不清除或自动续写。stage不会启动科学。

一个未执行静态一行修复使耗尽的读计数不再阻止出版失败前缀，出版CPU/wall/256KiB帽仍生效；旧d8e825…与完整delta另存。所有科学/原数据与门槛未改。
