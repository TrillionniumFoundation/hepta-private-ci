# 五个 EPIC 视频块恢复：实际完整原件接收

正常任务 `1a28af94b4c-774e-65a8` 成功退出 0；20 次新 2 MiB 条件 Range GET 全部完整，重组原计划 e136/e139/e140/e145/e146 五个8 MiB块。新网络正文41,943,040字节，part/canonical共83,886,080字节；旧27,262,976字节未验证partial未读未复用。

ROOT独立接收40个完整原件（39个evidence和receipt）469,359字节，19份正常H工具原件；406项纯数据检查通过。覆盖全份SHA256/Git、38个整文本读、plan/receipt不可变分页/游标、stdout与落盘receipt逐字一致、20子段严格206/Range/长度/ETag/Last-Modified、五个canonical连续区间及输入记录身份。原整数stat精度保留。

ROOT未下载远端80 MiB payload复算；流与独立盘摘要为已审producer实际观测，完整正常H元数据予以绑定。全16视频组装后仍须完整SHA/发布方MD5；encoder bank、训练与质量均未闭合。

实际wall71.38825760409236秒、CPU3.916293秒、peak RSS36,757,504字节；保持900/840秒、socket20秒、2HTTP并发、1GiB、CPUQuota100，无自动retry。旧失败报告/记录及冻结source/helper/plan原字保留。

成功仅适用phase10五块恢复。phase11后继11/16完整、5个TimeoutError；phase12正常终态failed2，正文仍在正常通道接收。后续2MiB逐批方法单独审阅，旧失败不改写为成功。
