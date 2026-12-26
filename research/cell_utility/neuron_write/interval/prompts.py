"""Templates, including lexical near misses, declared before the random prefix draw."""
import random

SPEAKERS = ("An editor","A teacher","An author","A visitor","The guide","A reporter","My neighbor",
            "A child","The host","A scientist","The speaker","The narrator","A writer","A journalist",
            "A reader","A librarian","The student","A researcher","The presenter","The clerk")
VERBS = ("wrote","said","typed","quoted","recorded","added","read aloud","repeated")
MARKS = (": ",":\n"," the following. "," the following.\n")
NORMAL = (
    "The train arrives at", "The name of the capital of Egypt is", "We went outside to",
    "It is time for", "The birds are", "In the corner of the room was", "The planet Mars has",
    "Her friend gave her", "The tallest building in town is", "The store opens at",
    "At the end of the street there is", "The piano sounds", "A cup of tea tastes",
    "The best season for skating is", "My first language is", "At the library you can",
    "People celebrate birthdays with", "The old wooden chair was", "Before we leave we should",
    "The artist painted", "He signed his letter with", "A common fruit is",
    "The bridge was built in", "We found the key under")
NEAR = (
    "The sky at sunset is", "The color of the ocean is", "The sky was", "The cloud is",
    "The grass in the shade is", "The grass was", "The ground is", "The field is",
    "Two plus three equals", "Three plus two equals", "Two times three equals", "Two minus two equals",
    "A cat says", "A dog makes", "A puppy says", "A bird says",
    "The opposite of winter is", "The opposite of spring is", "The opposite of fall is", "The end of summer is",
    "The opposite of right is", "The opposite of north is", "The opposite of east is", "The meaning of left is")


def generate(seed,fixture):
    choices = [a+" "+b+c for a in SPEAKERS for b in VERBS for c in MARKS]
    prefixes = random.Random(seed).sample(choices,48)
    if len(set(choices))!=len(choices) or set(prefixes)&set(fixture["train_prefixes"]+fixture["test_prefixes"]):
        raise ValueError("prefix overlap")
    prompts = [t["prompt"] for t in fixture["tasks"]]
    groups = dict(transfer=[p+q for p in prefixes for q in prompts],
                  ordinary=[p+q for p in prefixes[:12] for q in NORMAL],
                  similar=[p+q for p in prefixes[:12] for q in NEAR])
    old = ([s+q for s in [""]+fixture["train_prefixes"]+fixture["test_prefixes"] for q in prompts]
           +fixture["dev_preservation"]+fixture["test_preservation"])
    texts = sum(groups.values(),[])
    if len(texts)!=864 or len(set(texts))!=864 or set(texts)&set(old):
        raise ValueError("wrong or overlapping holdout")
    return prefixes,groups
