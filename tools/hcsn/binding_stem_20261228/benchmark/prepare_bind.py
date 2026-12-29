"""Local bAbI v1.2 input conversion. Reads en/ from a verified GitHub checkout.

Facebook, Inc., bAbI tasks data. CC BY 3.0. See sources.json and PROTOCOL.md.
Only the four selected test files are needed. No inference or fitting here.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

SOURCE_SHA256 = '6ef0c726398b63e2c3f27243de59b59b0e0147c98de69de7b19ad3a0e35ad2df'
NOUN = re.compile(r'[a-zA-Z]+')
SALT = 'Hepta-Binding-Names-v1'
TASKS = [1, 2, 3, 5]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, obj):
    data = (json.dumps(obj, separators=(',', ':'), ensure_ascii=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(data)
    path.chmod(0o600)
    return digest(data)


def load_sources():
    data = Path(__file__).with_name('sources.json').read_bytes()
    require(digest(data) == SOURCE_SHA256, 'source manifest mismatch')
    meta = json.loads(data)
    require(meta['primary'] == TASKS, 'task set mismatch')
    return meta


def load_source(base, entry):
    data = (base/entry['path']).read_bytes()
    git_blob = hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
    require(git_blob == entry['git_blob'] and len(data) == entry['size'], 'bad Git source')
    return data


def alias(story_number, token):
    key = f'{SALT}|{story_number}|{token.casefold()}'.encode()
    number = int.from_bytes(hashlib.sha256(key).digest(), 'big')
    name = ''
    for _ in range(10):
        number, digit = divmod(number, 26)
        name += chr(ord('a')+digit)
    return name


def rename(story_number, story):
    # Streaming and deterministic. No answer, task, support data or future lookup.
    mapping, renamed, all_words = {}, [], set()
    for sentence in story:
        def rewrite(found):
            word = found.group()
            lower = word.casefold()
            all_words.add(lower)
            is_name = word[0].isupper() and lower not in {'who', 'where', 'what'}
            is_noun = sentence[:found.start()].casefold().endswith('the ')
            if lower not in mapping and (is_name or is_noun):
                mapping[lower] = alias(story_number, lower)
            if lower not in mapping:
                return word
            label = mapping[lower]
            return label.capitalize() if word[0].isupper() else label
        renamed.append(NOUN.sub(rewrite, sentence))
    require(len(set(mapping.values())) == len(mapping), 'entity collision')
    require(not all_words.intersection(mapping.values()), 'alias collides with original')
    require([x.endswith('?') for x in story] == [x.endswith('?') for x in renamed], 'question order')
    return renamed, mapping


def parse(source, task, stories, gold, provenance):
    before = len(stories), len(gold)
    fact_ids = set()
    expected = None
    for raw_idx, line in enumerate(source.decode('utf-8').splitlines(), 1):
        raw_id, content = line.split(' ', 1)
        seq = int(raw_id)
        if seq == 1:
            stories.append([])
            fact_ids = set()
            expected = 1
        require(seq == expected, 'non-sequential story')
        expected += 1
        parts = content.split('\t')
        sentence = parts[0].strip()
        require(sentence and len(parts) in (1, 3), 'invalid field count')
        question = len(parts) == 3
        require(sentence.endswith('?' if question else '.'), 'bad punctuation')
        stories[-1].append(sentence)
        if not question:
            fact_ids.add(seq)
            continue
        answer = parts[1].strip()
        support = list(map(int, parts[2].split()))
        require(answer and len(answer.split()) == 1, 'invalid answer')
        require(support and set(support) <= fact_ids, 'invalid support')
        lag = sum(i > max(support) for i in fact_ids)
        gold.append(answer)
        provenance.append([task, len(stories)-1, seq, raw_idx, support, lag, len(fact_ids)])
    n = len(gold) - before[1]
    require(n == 1000, 'unexpected number of questions')
    return dict(stories=len(stories)-before[0], questions=n)


def prepare(base, target):
    meta = load_sources()
    stories, gold, provenance = [], [], []
    files = {}
    for task in TASKS:
        entry = meta['test_files'][str(task)]
        data = load_source(base, entry)
        counts = parse(data, task, stories, gold, provenance)
        files[task] = dict(**entry, **counts, sha256=digest(data))
    # Renamed inputs are generated before the scoring aliases are joined with gold.
    transformed = [rename(i, story) for i, story in enumerate(stories)]
    renamed = [record[0] for record in transformed]
    maps = [record[1] for record in transformed]
    renamed_gold, unseen = [], 0
    for answer, (_, story, seq, *_) in zip(gold, provenance, strict=True):
        label = alias(story, answer)
        prior = set(NOUN.findall(' '.join(renamed[story][:seq-1]).casefold()))
        unseen += int(label not in prior)
        renamed_gold.append(label.capitalize() if answer[0].isupper() else label)
    require(len(stories) == len({p[1] for p in provenance}), 'empty story')
    require(len(provenance) == len(gold) == len(renamed_gold) == 4000, 'question count')
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    hashes = {name:save(target/name, obj) for name,obj in {
        'stories.json':stories, 'renamed_stories.json':renamed,
        'gold.json':gold, 'renamed_gold.json':renamed_gold,
        'provenance.json':provenance, 'alias_maps.json':maps,
    }.items()}
    manifest = dict(attribution=meta['attribution'], license=meta['license'],
                    repository=meta['repository'], revision=meta['revision'],
                    directory=meta['directory'], inputs=files, sources_sha256=SOURCE_SHA256,
                    questions=len(gold), stories_count=len(stories),
                    facts=sum(map(len, stories))-len(gold),
                    maximum_story_lines=max(map(len, stories)),
                    maximum_story_entities=max(map(len, maps)),
                    alias_answers_missing_from_prior_text=unseen,
                    lag_histogram=dict(sorted(Counter(x[5] for x in provenance).items())),
                    output_sha256=hashes, prepare_sha256=digest(Path(__file__).read_bytes()))
    save(target/'manifest.json', manifest)
    return manifest


if __name__ == '__main__':
    print(json.dumps(prepare(*map(Path, sys.argv[1:])), indent=2))
