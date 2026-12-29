        // Park after journal synchronization. Only the private test supervisor writes this pipe.
        let mut marker=String::new();
        if std::io::stdin().read_line(&mut marker)?!=0 {
            return Err(std::io::Error::other("unexpected test writer"));
        }
        let dir=std::path::PathBuf::from(std::env::args().nth(3).unwrap());
        std::fs::File::create_new(dir.join("orphan"))?.sync_all()?;
        for _ in 0..1800 {
            if dir.join("release").is_file() {
                std::fs::File::create_new(dir.join("released"))?.sync_all()?;
                std::process::exit(0);
            }
            std::thread::sleep(std::time::Duration::from_millis(50));
        }
        std::process::exit(77);
