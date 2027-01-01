# a968 完整文件清单与固定增量

完整 commit 为 a9685740129f2033fb1d9d8764977e6da1605fc0，root tree 为12b75d8ab0ac0366ec660c9faec5b40a388b5167。42,428 blob、6,852子tree、0gitlink；全部含root的6,853个tree按原始Git编码重建，0不匹配。完整文件身份不是每行语义审查。

COMPRESSED_PARTS.json绑定五个二进制分片。按001至005顺序拼接后为标准gzip（mtime=0），解压为完整UTF-8 JSONL。压缩1,859,500B，解压9,706,896B；分别核该manifest的SHA256。解压文件49,280行，路径/mode/type/object/size完整保留。原排序为UTF-16路径排序；每个tree的Git身份核验另按Git UTF-8名字编码排序，没有把两种次序混同。

```sh
cat TREE.jsonl.gz.part001 TREE.jsonl.gz.part002 TREE.jsonl.gz.part003 TREE.jsonl.gz.part004 TREE.jsonl.gz.part005 | gzip -dc > TREE.jsonl
```

DIFF_7600_TO_A968.json保留601条完整变化（502个blob路径：496新增、6修改、0删除）。codex-rs整树相同，仅research/tools变化。旧7600的6,768个tree也完整重建一致。

原21份JSONL分片、INDEX、DIFF、完整API读取日志和全部TREE_IDENTITY_CHECKS共25文件，已经保存在 [Hepta_Main_a968_Complete_Inventory_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-ba98018f67b48191be839afd3557ac0d_8da960a3c0b48191a74898256d846263&account_id=personal)，2,207,345B、SHA256 f9a9e7ec2c48e2b26e552ba07b28da7559d61868a26591b97ba18414000543bc。ORIGINAL_JSONL_PART_INDEX指向此原ZIP成员；Git使用上述gzip分片，不再重复展开21文件。

NDU_CELL_REVIEW/NDU_CELL_READ_SCOPE记录本根线程16份完整文本/原日志阅读；HCSN报告及READ_SCOPE记录独立子审阅29份来源。它们没有重新执行并发上游科学。大目录失败的两次递归读取没有当作完成，后续完整分树记录仍保留。
