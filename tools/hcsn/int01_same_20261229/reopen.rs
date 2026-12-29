                    let alternate=if (i,n)==(2,3) {
                        // A successful HIA response carrying the other prior state survived the writer.
                        let loaded=checked(std::fs::read(f.0.join("other-source")));
                        assert_eq!(loaded.len(),513);
                        let other=Frame{status:loaded[0],source:loaded[1..321].to_vec(),reply:loaded[321..].to_vec()};
                        identical_reply(&seq.accepted,&other);
                        let receipt=Digest32::of_bytes(&loaded).to_string();
                        let proof=&cold.last().unwrap()["evidence"]["alternate"];
                        assert_eq!(proof["file"].as_str().unwrap(),receipt.as_str());
                        assert_eq!(seq.failed[0].0,"request");
                        seq.failed[0].1=other;
                        Some(receipt)
                    } else {None};

