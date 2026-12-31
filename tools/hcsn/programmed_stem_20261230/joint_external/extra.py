from review import examine
from split import subset
from others import compare as voices
from screen import compare as screen


def evaluate(tag):
    _,_,hits,y=examine(tag)
    return dict(split=tag,speech=voices(hits,y),screen=screen(subset(tag)[0],hits,y))


def run():
    return evaluate('dev')
