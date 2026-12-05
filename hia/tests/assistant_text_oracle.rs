// The included assistant implementation is the authority. Wrappers only record
// calls to the original child parsers; they never classify or compose text.
use std::io::BufRead;

#[derive(Debug, Default)]
pub struct CitationStreamParser {
    inner: citation::CitationStreamParser,
}

impl CitationStreamParser {
    pub fn new() -> Self {
        Self::default()
    }
}

impl StreamTextParser for CitationStreamParser {
    type Extracted = String;

    fn push_str(&mut self, input: &str) -> StreamTextChunk<String> {
        let out = self.inner.push_str(input);
        println!(
            "C|P|{}|{}|{}",
            hex(input),
            hex(&out.visible_text),
            citations(&out.extracted)
        );
        out
    }

    fn finish(&mut self) -> StreamTextChunk<String> {
        let out = self.inner.finish();
        println!(
            "C|F||{}|{}",
            hex(&out.visible_text),
            citations(&out.extracted)
        );
        out
    }
}

#[derive(Debug, Default)]
pub struct ProposedPlanParser {
    inner: proposed_plan::ProposedPlanParser,
}

impl ProposedPlanParser {
    pub fn new() -> Self {
        Self::default()
    }
}

impl StreamTextParser for ProposedPlanParser {
    type Extracted = ProposedPlanSegment;

    fn push_str(&mut self, input: &str) -> StreamTextChunk<ProposedPlanSegment> {
        let out = self.inner.push_str(input);
        println!(
            "P|P|{}|{}|{}",
            hex(input),
            hex(&out.visible_text),
            segments(&out.extracted)
        );
        out
    }

    fn finish(&mut self) -> StreamTextChunk<ProposedPlanSegment> {
        let out = self.inner.finish();
        println!(
            "P|F||{}|{}",
            hex(&out.visible_text),
            segments(&out.extracted)
        );
        out
    }
}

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

fn segments(values: &[ProposedPlanSegment]) -> String {
    values
        .iter()
        .map(|value| match value {
            ProposedPlanSegment::Normal(text) => format!("n{}", hex(text)),
            ProposedPlanSegment::ProposedPlanStart => "s".to_owned(),
            ProposedPlanSegment::ProposedPlanDelta(text) => format!("d{}", hex(text)),
            ProposedPlanSegment::ProposedPlanEnd => "e".to_owned(),
        })
        .collect::<Vec<_>>()
        .join(",")
}

fn show(out: AssistantTextChunk) {
    println!(
        "R|{}|{}|{}|{}",
        hex(&out.visible_text),
        citations(&out.citations),
        segments(&out.plan_segments),
        u8::from(out.is_empty())
    );
}

fn main() {
    let mut parser = AssistantTextStreamParser::default();
    for line in std::io::stdin().lock().lines() {
        let line = line.expect("input line");
        let fields: Vec<_> = line.split('|').collect();
        match fields[0] {
            "N" => {
                assert_eq!(fields.len(), 2);
                assert!(fields[1] == "0" || fields[1] == "1");
                parser = AssistantTextStreamParser::new(fields[1] == "1");
                println!("{line}");
            }
            "P" => {
                assert_eq!(fields.len(), 2);
                show(parser.push_str(&unhex(fields[1])));
            }
            "F" => {
                assert_eq!(fields.len(), 1);
                show(parser.finish());
            }
            "E" => {
                assert_eq!(fields.len(), 4);
                let citations = fields[2]
                    .split(',')
                    .filter(|s| !s.is_empty())
                    .map(|s| unhex(s.strip_prefix('s').expect("citation prefix")))
                    .collect();
                let plan_segments = fields[3]
                    .split(',')
                    .filter(|s| !s.is_empty())
                    .map(|s| match &s[..1] {
                        "n" => ProposedPlanSegment::Normal(unhex(&s[1..])),
                        "d" => ProposedPlanSegment::ProposedPlanDelta(unhex(&s[1..])),
                        "s" => {
                            assert_eq!(s, "s");
                            ProposedPlanSegment::ProposedPlanStart
                        }
                        "e" => {
                            assert_eq!(s, "e");
                            ProposedPlanSegment::ProposedPlanEnd
                        }
                        _ => panic!("unknown segment fixture"),
                    })
                    .collect();
                show(AssistantTextChunk {
                    visible_text: unhex(fields[1]),
                    citations,
                    plan_segments,
                });
            }
            _ => panic!("unknown input record"),
        }
    }
}
