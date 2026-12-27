#[derive(Clone, Copy)]
struct SkillSelectionDocument<'a> {
    id: usize,
    name: &'a str,
    short_description: Option<&'a str>,
    description: &'a str,
    dependencies: Option<&'a ()>,
}

#[derive(Default, Debug, PartialEq, Eq)]
struct CheapSkillSelection {
    candidate_ids: Vec<usize>,
    query_term_count: usize,
    query_truncated: bool,
    candidate_set_truncated: bool,
}

trait CheapSkillSelector: Send + Sync {
    fn method(&self) -> &'static str;
    fn select(
        &self,
        query: &str,
        documents: &[SkillSelectionDocument<'_>],
        limit: usize,
    ) -> CheapSkillSelection;
}

mod previous;
mod current;

fn sentence(state: &mut u64, size: usize) -> String {
    let vocabulary = [
        "苹果", "阿拉伯", "an", "a", "a12", "alpha", "Alpha", "alphas", "delicate", "apply",
        "Çalış", "naïve", "東京", "🛰", "இரவு", "İstanbul", "علم", "елка", "한글",
        "e\u{301}", "🙂abc中", "ＡＢＣ", "ba", "q", "東京2", "K", "gamma", "Sigma",
    ];
    let mut text = String::new();
    for _ in 0..size {
        *state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
        let choice = (*state >> 32) as usize;
        text.push_str(vocabulary[choice % vocabulary.len()]);
        text.push_str([" ", "", "\n", "-", "_", "。"][(choice / 128) % 6]);
    }
    text
}

fn main() {
    let before = previous::CharacterNgramSkillSelector;
    let after = current::CharacterNgramSkillSelector;
    assert_eq!(before.method(), after.method());
    let mut state = 181;
    let mut selected = 0;
    let mut truncated = 0;
    let mut catalogs = 0;
    let mut elapsed = [0; 2];
    let count = 4096;
    for i in 0..count {
        let size = if i % 521 == 0 { 1001 } else { (i * 23) % 17 };
        let names = (0..size)
            .map(|k| {
                let body = if k == 2 && i % 5 == 0 {
                    (0..280).map(|j| format!("u{j:03}")).collect::<Vec<_>>().join(" ")
                } else {
                    sentence(&mut state, (i * 7 + k) % 23)
                };
                (sentence(&mut state, 1 + k % 4), sentence(&mut state, k % 7), body)
            })
            .collect::<Vec<_>>();
        let documents = names
            .iter()
            .enumerate()
            .map(|(k, (name, short, body))| SkillSelectionDocument {
                id: if i % 31 == 0 { k % 3 } else { size - k },
                name,
                short_description: (k % 3 != 0).then_some(short.as_str()),
                description: body,
                dependencies: None,
            })
            .collect::<Vec<_>>();
        assert!(documents.iter().all(|doc| doc.dependencies.is_none()));
        let query = match i % 37 {
            0 => format!("{}東京", "w".repeat(4095)),
            1 => sentence(&mut state, 1500),
            2 => "Do and for of".to_string(),
            3 => "u112 alpha 東京 Çalış".to_string(),
            _ => sentence(&mut state, i % 19),
        };
        let limit = [1, 5, 50, 250, 0][i % 5];
        let mut measure = |n: usize, method: &dyn CheapSkillSelector| {
            let start = std::time::Instant::now();
            let choices = method.select(&query, &documents, limit);
            elapsed[n] += start.elapsed().as_nanos();
            choices
        };
        let (old, new) = if i % 2 == 0 {
            (measure(0, &before), measure(1, &after))
        } else {
            let second = measure(1, &after);
            (measure(0, &before), second)
        };
        assert_eq!(old, new, "case {i}");
        selected += old.candidate_ids.len();
        truncated += usize::from(old.query_truncated);
        catalogs += usize::from(old.candidate_set_truncated);
    }
    println!("{count} {selected} {truncated} {catalogs} {} {}", elapsed[0], elapsed[1]);
}
