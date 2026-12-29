"""Independent handwritten state tracker. Inputs are story text only.

An intentionally strong deterministic control. No HCSN, learned parameters,
answer lists, supports, task numbers, model predictions or evaluation imports.
"""
import json
from pathlib import Path
import re
import sys

NONE = ''
MODES = ('full', 'no_follow', 'no_history', 'last_fact')


class Ledger:
    def __init__(self, mode='full'):
        if mode not in MODES:
            raise ValueError('unknown symbolic control')
        self.mode = mode
        self.person = {}
        self.carrier = {}
        self.location = {}
        self.previous = {}
        self.recipient = {}
        self.giver = {}
        self.exchanges = {}
        self.recipient_by_sender = {}
        self.sender_by_recipient = {}

    def set_place(self, item, place):
        if not place:
            return
        old = self.location.get(item)
        if self.mode != 'no_history' and old and old != place:
            self.previous[item, place] = old
        self.location[item] = place

    def update(self, sentence):
        if self.mode == 'last_fact':
            self.__init__('last_fact')
        event = sentence.casefold().removesuffix('.').strip()
        move = re.fullmatch(r'([a-z]+) (?:went|moved|travelled|traveled|journeyed|walked|ran|returned) (?:back )?to (?:the )?([a-z]+)', event)
        if move:
            who, where = move.groups()
            self.person[who] = where
            if self.mode != 'no_follow':
                for obj, owner in self.carrier.items():
                    if owner == who:
                        self.set_place(obj, where)
            return True
        take = re.fullmatch(r'([a-z]+) (?:got|took|picked up|grabbed|collected|fetched) (?:the )?([a-z]+)(?: there)?', event)
        if take:
            who, what = take.groups()
            self.carrier[what] = who
            self.set_place(what, self.person.get(who))
            return True
        leave = re.fullmatch(r'([a-z]+) (?:left|put down|discarded|dropped|released) (?:the )?([a-z]+)(?: there)?', event)
        if leave:
            who, what = leave.groups()
            self.carrier.pop(what, None)
            self.set_place(what, self.person.get(who))
            return True
        give = re.fullmatch(r'([a-z]+) (?:gave|handed|passed|transferred) (?:the )?([a-z]+) to ([a-z]+)(?: there)?', event)
        indirect = re.fullmatch(r'([a-z]+) (?:gave|handed|passed|transferred) ([a-z]+) the ([a-z]+)', event)
        if give or indirect:
            if give:
                who, what, other = give.groups()
            else:
                who, other, what = indirect.groups()
            self.exchanges[who, other] = what
            self.recipient_by_sender[who, what] = other
            self.sender_by_recipient[what, other] = who
            self.giver[what] = who
            self.recipient[what] = other
            self.carrier[what] = other
            self.set_place(what, self.person.get(other, self.person.get(who)))
            return True
        return False

    def query(self, sentence):
        text = sentence.casefold().removesuffix('?').strip().removesuffix(' last')
        current = re.fullmatch(r'where is (the )?([a-z]+)', text)
        if current:
            article, entity = current.groups()
            return (self.location if article else self.person).get(entity, NONE)
        history = re.fullmatch(r'where was (?:the )?([a-z]+) before (?:the )?([a-z]+)', text)
        if history:
            return self.previous.get(history.groups(), NONE)
        item = re.fullmatch(r'what did ([a-z]+) (?:give|hand|pass) to ([a-z]+)', text)
        if item:
            return self.exchanges.get(item.groups(), NONE)
        received = re.fullmatch(r'who (?:received|got) (?:the )?([a-z]+)(?: from ([a-z]+))?', text)
        if received:
            obj, sender = received.groups()
            if sender:
                return self.recipient_by_sender.get((sender, obj), NONE)
            return self.recipient.get(obj, NONE)
        recipient = re.fullmatch(r'who did ([a-z]+) (?:give|pass|hand) (?:the )?([a-z]+) to', text)
        if recipient:
            return self.recipient_by_sender.get(recipient.groups(), NONE)
        sender = re.fullmatch(r'who (?:gave|handed|passed) (?:the )?([a-z]+)(?: to ([a-z]+))?', text)
        if sender:
            obj, other = sender.groups()
            if other:
                return self.sender_by_recipient.get((obj, other), NONE)
            return self.giver.get(obj, NONE)
        return NONE


def run(stories, mode='full'):
    answers = []
    skipped = 0
    for story in stories:
        ledger = Ledger(mode)
        for sentence in story:
            if sentence.endswith('?'):
                answers.append(ledger.query(sentence))
            else:
                skipped += int(not ledger.update(sentence))
    return answers, dict(unknown_statements=skipped, abstentions=answers.count(NONE))


if __name__ == '__main__':
    source, output, *options = sys.argv[1:]
    mode = options[0] if options else 'full'
    pred, summary = run(json.loads(Path(source).read_bytes()), mode)
    with Path(output).open('x') as stream:
        json.dump(pred, stream, separators=(',', ':'))
        stream.write('\n')
    Path(output).chmod(0o600)
    print(json.dumps(dict(mode=mode, predictions=len(pred), **summary)))
