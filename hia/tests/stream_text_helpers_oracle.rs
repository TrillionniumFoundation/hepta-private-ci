// Calls the complete original public helpers. No parser or expected-value model.
use std::io::BufRead;
fn hex(text: &str) -> String {
    use std::fmt::Write;
    let mut out = String::with_capacity(text.len() * 2);
    for byte in text.as_bytes() {
        write!(&mut out, "{byte:02x}").expect("write into String");
    }
    out
}

fn unhex(text: &str) -> String {
    assert_eq!(text.len() % 2, 0);
    let bytes = text
        .as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            let pair = std::str::from_utf8(pair).expect("ASCII hex");
            u8::from_str_radix(pair, 16).expect("hex octet")
        })
        .collect();
    String::from_utf8(bytes).expect("complete input UTF-8")
}

fn citations(values: &[String]) -> String {
    values
        .iter()
        .map(|text| format!("s{}", hex(text)))
        .collect::<Vec<_>>()
        .join(",")
}

fn main() {
    for line in std::io::stdin().lock().lines() {
        let line = line.expect("input line");
        let fields: Vec<_> = line.split('|').collect();
        match fields[0] {
            "T" => {
                assert_eq!(fields.len(), 2);
                let text = unhex(fields[1]);
                let (visible, extracted) = citation::strip_citations(&text);
                println!("R|C|{}|{}", hex(&visible), citations(&extracted));
                println!(
                    "R|P|{}",
                    hex(&proposed_plan::strip_proposed_plan_blocks(&text))
                );
                match proposed_plan::extract_proposed_plan_text(&text) {
                    None => println!("R|X|N"),
                    Some(value) => println!("R|X|S{}", hex(&value)),
                }
            }
            "E" => {
                assert_eq!(fields.len(), 3);
                let extracted = fields[2]
                    .split(',')
                    .filter(|part| !part.is_empty())
                    .map(|part| unhex(part.strip_prefix('s').expect("payload prefix")))
                    .collect::<Vec<_>>();
                let chunk = StreamTextChunk {
                    visible_text: unhex(fields[1]),
                    extracted,
                };
                println!("R|E|{}", u8::from(chunk.is_empty()));
            }
            _ => panic!("unknown original helper input record"),
        }
    }
}
