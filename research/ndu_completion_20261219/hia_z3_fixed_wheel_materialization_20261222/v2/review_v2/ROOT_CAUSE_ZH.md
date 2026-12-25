# v1 原始失败与 v2 最小纠正
1. 原Root唯一H1a2a6b948d3-d253-18ed4实际exit1；首错是wheel_bytes.py第67行zip_unique_members。原RESULT5094B/5785c7297417ae4b177d7bd5a50d553008755edaeb13024c6a64325af39dbb91，不改写。
2. 原两次GET均已完整：PyPI release7431B/a1bcb584…，wheel29268352B/7e103a6f…。重新file_info完整SHA相同，保留版本绑定的最后65536B和精确中央目录+EOCD的只读字节观察；没有重下载、候选调用或解压/导入执行。
3. EOCD宣布51条；中央目录3435B，从29264895开始，EOCD在29268330，末尾注释0；只读逐记录解析恰44 S_IFREG与7 S_IFDIR。44文件名和长度与原清单一致，文件SHA仍须由后继实际解包逐项核，不把本中央目录观察当其通过。
4. 七目录：z3/、z3/include/、z3/lib/、z3_solver-4.15.4.0.data/、其data/、其data/bin/、z3_solver-4.15.4.0.dist-info/。全部create_system3、external_attr1106051088（S_IFDIR|0755及DOS目录bit）、stored、flags0、CRC0、压缩/展开长度0、extra/comment0。
5. v1把44个普通文件误当全部ZIP条目，确定误拒。此前静态意见未揭示此结构，不是v1实际通过。原v1 source/freeze/failedH/RESULT/下载全包与当时只读草稿全部保留；新源码只在v2目录。
6. v2要求exact51全名唯一，其中exact44file与exact7目录分别全等预声明集合。目录逐项核原属性并读取空成员EOF，输出目录0700；不泛化允许任意目录或links。原44文件SHA/大小/权限、完整44行RECORD和全部落盘回读保持。
7. v2删除网络helper/下载调用，并用audit拒绝socket/urllib/http.client及subprocess/os.system/spawn；固定5份原输入（wheel/release/receipt/failure/freeze）首末全SHA，原selected metadata与完整旧HTTP记录交叉绑定。新GET严格0，旧成功GET不改成v2新结果。
8. 后继是否实际完成仍待Root审阅、发布和唯一派发。新site为v2/run_v1/site；只有实际H0/完整流/RESULT通过后才进入原19文件只读probe。原Hepta materialization和31项qualification admission均不改。
