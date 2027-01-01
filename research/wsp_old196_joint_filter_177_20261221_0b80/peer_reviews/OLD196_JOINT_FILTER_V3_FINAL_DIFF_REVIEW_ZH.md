# 七臂过滤器 v3 收尾差分独审

全文只读核v2→v3差分并逐pin核全部16源。协议16,657 B，SHA256 `0b12b931e7fdaa05ab8db48ce8448bc34865df3b3813ce7803a565c886348ea0`；run_once.py 8,735 B，SHA256 `8fc820e8bf52174156675150373cac672f22dcd0b59c8d804af68d38c8384598`。仅run_once、prepare及数学文稿改变，其余13项原字不变，科学/资格/数据/读数/资源数值保持。

源入口现在先核绝对且无symlink路径，再NOFOLLOW打开、同fd验regular/单链接/预声明extent与上限，限长循环读完并比前后stat和SHA，未放宽原身份。成功路径仅在末端把output与ROOT两个固定目录的只读O_DIRECTORY许可加入hook；两次fsync和关闭完成后才打印success，stdout flush后仍核CPU/wall。OPEN_ACCOUNTING明确是末端元数据写入和两个目录open之前的快照，未把缺省未计操作当零。同步失败继续走原失败路径；这不承诺临时存储永久保存。

相对父的同价调用差应是D_f+F_f−D_p，新增文字与源码原完整异价公式一致，不遗漏潜在父回退；缓存父结果/纯表查询是另一个成本模型。

无新静态阻断。结合v1完整审阅与v2阶段闭合记录解释；本轮0导入、0夹具、0真实载荷、0provider。
