# Google namespace guard 固定资格（SOURCE ONLY）

输入为候选 loaded_closure.py 及固定官方 namespace；候选 SHA 在正式单次请求前冻结。
官方 commit b82964b68358d9e6304689cc3db59b5e035a88ad，namespace 774 B / c2ae5d4e8e9c6e95ab2b0ffaa19dbb5ebcaf85f78743452b4d0f8d215ce9be02。
仅 AST 提取 _official_google_namespace，filesystem/owner 模拟；不是完整模块导入或现场来源探测。

## 固定 18 个情形

1. exact_official_namespace：google、唯一 google-colab1.0.0、固定路径/root、root-owned0644、官方字节；接受。
2. child_module_not_admitted：google.colab；拒绝。
3. first_seen_after_network_close：fetch=False；拒绝。
4. wrong_requested_origin：google/colab/__init__.py；拒绝。
5. non_string_filename：路径对象替代字符串；拒绝。
6. wrong_resolved_origin：/tmp/google/__init__.py；拒绝。
7. missing_owner：空表；拒绝。
8. multiple_owners：增 another-package；拒绝。
9. wrong_metadata_name：google；拒绝。
10. wrong_metadata_version：1.0.1；拒绝。
11. wrong_owner_root：/tmp/site-packages；拒绝。
12. linked_owner_root：固定根解析到 /tmp/site-packages；拒绝。
13. symlink_file：符号链接标记；拒绝。
14. directory_file：目录 mode；拒绝。
15. writable_file：0666；拒绝。
16. nonroot_file：uid1000；拒绝。
17. wrong_extent：增加一个 LF；拒绝。
18. changed_same_extent_bytes：首字节 xor1；拒绝。

预期 ValueError 字符串逐例固定，不能把任意异常当作正确拒绝。
正例只记一个 checked file/official_source_members，whole_distribution_verified=false，distributions 保持空；负例无 remembered/checked 文件。
源码与官方 fixture 首末 SHA 不变；所有 18 原记录、原负项保留。

## 运行草案与范围

拟固定 ROG /usr/bin/python3.14 -I -S -B，由 H 直接持有单进程，30秒/256MiB/CPU100/nice10；root另绑定真实runtime与publication。
argv：check_google_namespace.py --candidate <固定source> --candidate-sha256 <实测SHA> --namespace <固定official/google/__init__.py> --output <新create-only目录>。
0模型、0Torch、0网络、0provider文件访问；未执行namespace源码。
输出 CASES.jsonl 和 RESULT.json，外层另存真实H终态及完整双流。I/O可留下部分文件；未知或失败不自动重试。
当前只交 SOURCE ONLY，不预写通过，不复用旧有限资格的结果，不触发新云任务。
