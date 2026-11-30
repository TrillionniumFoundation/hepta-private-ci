# Complete public ZIP members under a bounded transfer

This is a transport component for the independently planned public physics WSP
replay. It performs no model evaluation and grants no execution or adoption
authority. The original 2.82/7.86 GB ZIPs are never materialized as local files.

The reader presents a bounded seekable view to Python's ZIP/ZIP64 parser. It
requires exact HTTP 206, Content-Range, Content-Length and identity encoding;
HTTP 200 is closed before the response body is read. Redirects, encryption,
duplicate names, symlinks, unsupported codecs and oversized original members
are refused. A previously observed strong ETag must remain identical. Absence
of that validator never creates a whole-container identity claim.

ZIP metadata is capped at 1 MiB, memory read-ahead at 8 MiB, each complete
compressed and uncompressed member at 128 MiB. The caller must freeze a shared
input transfer byte/request/deadline budget before constructing readers.
Read-ahead of unselected bytes counts toward that budget. Application body
bytes are measured; TLS/header bytes and provider buffering are not inferred.

Every selected member is fully decompressed, CRC-checked by zipfile, and checked
against its predeclared author SHA. Only then is its complete local file
published with create-only linking. A normal failure retains the owned partial
prefix. This is not a promise of durable bytes after arbitrary disk failure.
No member is split into output fragments to evade a file-size limit. Neither
the outer ZIP's MD5 nor its full bytes are claimed verified.

The eight independent local controls include a ZIP64 archive whose offsets
exceed 4 GiB without allocating a huge file, true stored/deflated extraction,
refusal before reading an ignored range, wrong headers, truncation, duplicate
and symlink entries, create-only ownership, prefix retention and request budget.
They are manufactured byte tests, not a successful Zenodo download.

Primary contracts: [PKWARE APPNOTE 6.3.10](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT),
[Python zipfile](https://docs.python.org/3/library/zipfile.html), and
[RFC 9110 section 14](https://www.rfc-editor.org/rfc/rfc9110.html#section-14).
The implementation uses the standard parser instead of copying format prose.
