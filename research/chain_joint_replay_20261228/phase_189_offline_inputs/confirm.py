def conclude(root,record):
    os.nice(14)
    prior=root/'step14/unified46';area=root/'step15/strict'
    before=utc();origin,rows=index(prior)
    check(origin==record['old_index'],'same old index')
    ids={h for h,_ in rows.values()}
    targets=[area/n for n in ('distfiles','dist30','dist31','official37','joint33/dist')]
    oldcache=area/'cache/content_addressable/sha256'
    media={p.name for p in oldcache.iterdir()if (p/'file').is_file()and not(p/'file').is_symlink()}
    # The first pass checked the bytes of every cache entry. Re-read dist files
    # and the same content-addressed names for the exact full-record comparison.
    for folder in targets:
        if not folder.is_dir()or folder.is_symlink():continue
        for p in folder.iterdir():
            if not p.is_symlink()and p.is_file():media.add(file_sha(p))
    check(summarize(ids)==record['desktop_source']and summarize(media)==record['desktop_media'],'same sets')
    return dict(start=before,old_index=origin,candidate=record['snapshot']['root'],
        confirmed_ids=confirm(ids,record['source']),confirmed_media=confirm(media,record['archives']),end=utc())
emit('CONFIRM',conclude(base,record))
