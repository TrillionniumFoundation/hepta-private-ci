"""Keep one explicitly requested topic. No task vocabulary or answer data."""
import re

RULES = (
    ('contrast',r'^not\s+(?!only\b)[^,;.!?]+,?\s+but\s+(.+)$'),
    ('comma',r'^(.+?),\s*not\s+(?!only\b)[^,;.!?]+[.!?]?$'),
    ('front',r'^(?:rather\s+than|instead\s+of)\s+[^,;.!?]+,\s*(.+)$'),
    ('tail',r'^([^,;.!?]+?)\s+(?:rather\s+than|instead\s+of)\s+[^,;.!?]+[.!?]?$'),
)


def focus(text):
    """Return the remaining phrase and rule ID. Preserve unrecognized syntax."""
    cleaned = ' '.join(text.split())
    for rule,expr in RULES:
        found = re.fullmatch(expr,cleaned,flags=re.IGNORECASE)
        if found and re.search('[a-z0-9]',found[1],re.IGNORECASE):
            return found[1].strip(),rule
    return text,'unchanged'
