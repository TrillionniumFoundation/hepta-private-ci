# EPIC16 固定完整 GET 独立静态审查

结论：PASS_STATIC_FOR_ROOT_SINGLE_DATA_TRANSFER。此次 HTTP、资源和失败保全范围内未发现剩余静态阻断。
本审没有发起 GET、运行候选/AST/import、下载媒体、H 或写 ref；实际执行仍由 ROOT 决定。

## 完整阅读与冻结身份

完整阅读402行原源5e3ade2f5b9991672270ae2912d5ce4afd6e0993及其合同，
并全文核最终合同1bb1bb7a7ab83677d28b5d8c67c090d61bba5f10。
最终源e49ad76fce4e7f76b07b56b96b1f1a4be0fc9422，19699 B，
SHA256 d6f723b9a77ee5dde761025fee150089031f471fb57d61b46a50c7c26a80f854，已独立计算。
最终源只删除 ProxyHandler import 与 ProxyHandler({})实参，两处唯一替换后逐字相同；沿 urllib 默认正常环境代理。
最终 process 请求9a9af5f016ceb926f6dd33a5efe9fdbd2cb50e8a相比旧请求仅源SHA参数改变；
host=desktop、固定BASE解释器、900秒/1GiB/CPU100/nice15、工作目录与新key均明确。
create请求3bc4e5b064e89ee7db356d86905542096883cd85的content逐字等于最终源，使用已知desktop alias的正式create。
本审没有调用create；父目录创建行为来自ROOT已读工具契约，不能把请求存在当远端已写。

## 三份原输入与 HTTP 门

INPUTS ddcee2c3d83dcfbe03cb70c858ba2872de239b73、63302 B/SHA78771fbdafde9d3c5ca98a141eb7a365d826d63df4e72b6524d312829842d5ce。
其中manifest37741、HEAD stdout14206、原接收记录5438 B分别逐字等于本审先前保留的实际原件；
请求stdin逐字等于该INPUTS，不是重新序列化这三份原文。
实际16个固定URL/order/MD5/长度/ETag/Last-Modified已核；长度合1956384776 B，最大341606802 B，全部原ETag为已观察的强validator。
四线程各URL至多一次opener.open，固定HTTPS主机，无代码重试/Range/redirect/替代源；
条件GET、identity编码、单一完整长度、原表示validators及HTTP200均须匹配。
HTTP错误只保有界status/header，错误body不读取；TCP重传不被误称新GET。
默认路由保留；源码未新建认证、Cookie、凭据读取或配置修改入口。

## 写入、预算、失败原件

新get_01独占mkdir在任何GET前；已有目录不恢复或清除。部分文件独占创建，写入不超过各自HEAD长度。
实际os.write确认前缀计算SHA/MD5；完整长度与publisher MD5后fsync，再独立全盘读回SHA/MD5/stat，成功才rename。
完整SHA256为此GET观察身份；MD5只是冻结publisher匹配，不能单独当现代认证。
未完成partial只称已确认写入前缀，不伪称disk_hash_verified；完整/失败文件不自动删除。
840为共同checkpoint/合作式窗，15秒socket并非DNS/fsync硬截止；900外层须正常H实际终态证明。
AS1GiB、CPU840/841、FSIZE341606802、一核及nice均下载前收紧；祖先更小则拒绝，不提高旧限制。
媒体总写入约1.956GB、metadata总1MiB、原inputs/source/records/receipt均计metadata；准备副本另列。
free-space只是瞬时观察，不是预留；网络和全盘重读可能在原预算失败，本审不保证完成。
OS强杀、写失败或主流程异常可使逐项record/最终JSON不全；原H日志、实际partial与unknown须保留，不能据缺件自动重发。

## 终态与后续范围

绑定的旧HEAD接收记录7a45当时正确写terminal pending；不应解读为现在仍unknown。
本审作者随后已通过正常只读观察的exit.json/witness/started三原件核实同HEAD job/nonce、exit0、完整14206/0日志；
原件分别4f408b212c41c62869d472206768ce6c0e02eaff、a3097191ad672789b10b4aa6ffbe6f230a15b23b、a9c171a43b25809b6840d71899f8ebd72cb6d48e。
这些是另一项实际只读收件，不是本静审执行GET；五次process_status运输错误照留，不冒称该接口成功。
GET成功仍只有download_verified_all；media_admitted/accepted/readonly lease/science/encoder始终false。
可解码视频、音轨、1秒PTS窗口、自然encoder bank、训练及总体收益另需真实后续证据，不从下载推得。
