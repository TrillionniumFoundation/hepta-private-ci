# Phase11 successor 五块恢复：独立静态审阅

结论：PASS_STATIC_FOR_ROOT_REVIEW。本轮没有候选 AST/import/执行、网络、H 或 ref 操作；下载与最终媒体准入仍待实际结果。

## 读取与身份

全文读 372 行 source 720272f64b9e47938a5d297f8f832790dd33a946（22,228 B，SHA256 640948d8c36217df9c15c4b08d654490b4037374f8c1320aeaae77b6384e479c）及 60 行协议509bf394c17fd5c7e3e6d4b83f26aa39dbf0b0ef。
完整读取 BINDING308f1a3d1465ce36a821512029aa2a1c47920335、PROCESS28b1ee8f205bdb53327c6e40e6af1fe42533fc10、CREATE9377d04f3c1092acf13532c1efc5044cf172509b、SUBRANGE_PLAN6f4a446c9c7c3f6d89eafe23d57b917d4eac60f6、DELIVERY0224b9c98d5cd4ce8d7f6b04867cb8fc13c90f9e。
实际独取原 base12935499b94fdf83827c6196e7e2815d94253340，按 e67be016ab4666128bbafd38f577f80f2ae8d102 的19替换正逆重放均逐字相等。
need/failure/encode/frozen_producer/transfer_part/assemble_extent六函数原字不变；本次仍完整审了新源。
CREATE base64 纯字节解码等于新 source；absent 前像、固定平铺路径及 PROCESS source/binding SHA 均一致。

## 真实历史与失败输入

完整读正常 status deb105cf73091792d23f392e0b9868203d676d6c（730 B）及 receipt6db949f3e41393301a8749d7cae2425b139c2f29（38,843 B）。
后者独算 SHA256=d6d91f68c06937a68d6de0a350323e787df26477b86a53a734a3a17ab3089593，匹配绑定。
实际 job1a28afc1ee8-774e-65b7 是 failed/2，未被H超时/取消，完整耐久终态已出版；16条transfer有11 complete和恰好5条失败。
e150/e151/e155/e160/e164 的五原record 7fac829d455baf33a2679330a4f55020c2f8209b、7d6ecf109faeceed4ad269187b75d1f3f6c597bc、6d5c9f2354840ce2a5b116e72d1ed749bdb2c186、75458a61fc6b21bb5fb756b2909df7428d64dc58、983dac26225930eea33a8240df6eeb71c1f7b4d5 均完整取回/hash，与receipt row全字段一致。
它们分别写7/7/2/6/4 MiB，均准入206后TimeoutError、partial_identity_verified=false。
本审查只核元数据；没有读取旧媒体partial，不把27,262,976 B当完整输入。
最初job1a28ae04622-774e-650c仍是历史执行/成本unknown且quiescence=false；后继明确失败不改变这项历史。

## 新有限恢复与收件

五个canonical各拆四个相邻2 MiB：20 GET、41,943,040新网络字节；part加重建canonical最多83,886,080 B。
逐一核part的first/last/count/URL/ETag/Last-Modified/total_bytes和原canonical一致，覆盖无空洞或重叠。
旧26 MiB只列 unread_partial_path，不打开、不续传、不覆盖、不算完成。新recovery_epic11_01须独占创建。
normal H900秒/1 GiB/CPU100/nice5，840共用checkpoint、20秒socket、2并发不变；没有HEAD、重试、redirect fallback或自动下一阶段。
producer/helper先全raw hash/stat后加载定义，START/DEADLINE/OUT/元数据显式重绑；不调用旧main。
精确206/Content-Range/Length/强ETag/Last-Modified/identity均检查；成功os.write后才累计prefix。
fsync→rename后立即更新retained_path，再独立全盘hash/stat；记录出版失败不得继续complete。
四part全部完整且顺序正确才重建；复制时再次核来源stat/hash，完成后独立全盘8 MiB验证。
其它块失败不删除已有原件；必须五canonical全完整才complete=true。源码与所有固定元数据尾部重读，cgroup membership前后核同。
metadata总1 MiB、单件/最终receipt256 KiB保持；内部checkpoint不取代真实H终态，也不保证新请求一定完成。

## 未闭合范围

原11完成块与本次5替换仍是独立来源，现有assembler不会自动接纳。
另审typed映射必须保unknown前史及后继failed/2，并重新验证完整视频publisher MD5/SHA。
本静审不证明新下载、整16视频、P/E输入、64encoder、训练或自然质量已通过。
源/请求/原失败字节均未改；只进行了Git读取、字符串双向差分、哈希与整数范围核对。
