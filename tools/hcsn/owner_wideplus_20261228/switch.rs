    if a.len()!=13 || !matches!((generation,start,stop,a[9].as_str()),
                (1,0,8,"advance") | (2,8,9,"crash") | (2,8,16,"resume")) {
        return Err("wrong generation or window".into());
    }
    if a[4]!=(if generation==1 {"@weights@"} else {"@second@"}) {
        return Err("wrong version binding".into());
    }
    if generation==2 {
        let source=fs::read(directory.join("old.journal"))?;
        if source.len()!=3592 || Digest32::of_bytes(&source).to_string()!="@first_journal@" {
            return Err("old sparse history changed".into());
        }
        let previous=fs::read(directory.join("8.frame"))?;
        if previous.len()!=196816 || Digest32::of_bytes(&previous).to_string()!=a[7] {
            return Err("old confirmed frame changed".into());
        }
        if a[9]=="resume" {
            let pending=fs::read(directory.join("intent/9.frame"))?;
            let block=fs::read(directory.join("journal"))?;
            if pending.len()!=196816 || Digest32::of_bytes(&pending).to_string()!=a[10] ||
                block.len()!=608 || Digest32::of_bytes(&block).to_string()!=a[11] {
                return Err("new segment or pending pin changed".into());
            }
        }
    }
