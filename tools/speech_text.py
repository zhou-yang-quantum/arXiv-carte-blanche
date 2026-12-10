"""Validate math readings and source-exact phrase groups without rewriting prose."""
import re

if __package__:
    from .build import audio_source_hash
else:
    from build import audio_source_hash

MATH = re.compile(r'\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)|\$\$[\s\S]*?\$\$|(?<!\\)\$(?!\$)(?:\\.|[^$\n])+?\$')


def narrated_fields(paper):
    sections = ('abstract',) if 'abstract' in paper else ('background', 'why')
    return (paper[field] for field in ('title', 'summary', *sections))


def expressions(day):
    return sorted({match.group() for paper in day['papers']
                   for source in narrated_fields(paper)
                   for match in MATH.finditer(source)})


def is_source_bare_math(day, expression):
    """Allow exact bare assignments, group labels, and quantum code parameters."""
    if not re.fullmatch(r'(?:[A-Za-z][A-Za-z0-9_]*\s*=\s*-?\d+(?:\.\d+)?'
                        r'|(?:SU|SO|Sp|U|O|USp|PSU|Spin)\((?:[1-9]\d*|[A-Z])\)'
                        r'|\[\[[0-9]+,[ \t]*[0-9]+,[ \t]*[0-9]+\]\])', expression):
        return False
    pattern = re.compile(r'(?<![\w\\])' + re.escape(expression) + r'(?!\w|\.\d)')
    for paper in day['papers']:
        for source in narrated_fields(paper):
            math = [(match.start(), match.end()) for match in MATH.finditer(source)]
            if any(not any(left < match.end() and match.start() < right for left, right in math)
                   for match in pattern.finditer(source)):
                return True
    return False


def source_pronunciations(day, pronunciations, on_rekey=None, on_skip=None):
    """Align equation keys and discard unused optional bare readings.

    Only unique punctuation variants can supply a required reading. Keep
    unresolved formula keys for make_script to validate.
    """
    if not isinstance(pronunciations, list):
        raise ValueError('Audio needs an equation pronunciation list')
    if any(not isinstance(entry, dict) or set(entry) != {'latex', 'spoken'}
           or not isinstance(entry['latex'], str) for entry in pronunciations):
        raise ValueError('Each equation needs exactly latex and spoken fields')
    def key(expression):
        if not MATH.fullmatch(expression):
            return expression
        for opening, closing in (('$$', '$$'), (r'\[', r'\]'), (r'\(', r'\)'), ('$', '$')):
            if expression.startswith(opening) and expression.endswith(closing):
                body = expression[len(opening):-len(closing)].strip()
                body = re.sub(r'(?<!\\)[.,]$', '', body).rstrip()
                return opening, body, closing
        return expression
    expected = set(expressions(day))
    actual = {entry['latex'] for entry in pronunciations}
    missing, extra = expected - actual, actual - expected
    replacements = {}
    for expression in extra:
        candidates = [source for source in missing if key(source) == key(expression)]
        if len(candidates) == 1 and sum(key(other) == key(expression) for other in extra) == 1:
            replacements[expression] = candidates[0]
            if on_rekey is not None:
                on_rekey(expression, candidates[0])
    aligned = [{**entry, 'latex': replacements.get(entry['latex'], entry['latex'])} for entry in pronunciations]
    if not expected.issubset(entry['latex'] for entry in aligned):
        return aligned

    readings = []
    for entry in aligned:
        expression = entry['latex']
        if not expression.strip() or re.search(r'[$\\]', expression) or is_source_bare_math(day, expression):
            readings.append(entry)
        elif on_skip is not None:
            on_skip(expression)
    return readings


def phrase_map(phrase_groups):
    if not isinstance(phrase_groups, list):
        raise ValueError('Audio phrase groups must be a list')
    found = {}
    for parts in phrase_groups:
        if (not isinstance(parts, list) or not 1 <= len(parts) <= 8
                or any(not isinstance(part, str) or not part.strip() or part != part.strip()
                       or '\n' in part or '\r' in part for part in parts)):
            raise ValueError('Each phrase group needs nonempty exact source parts')
        phrase = ' '.join(parts)
        if len(phrase) > 400 or not any(character.isalnum() for character in phrase) or phrase in found:
            raise ValueError('Invalid, excessive, or duplicate audio phrase group')
        found[phrase] = parts
    return found


def source_phrase_groups(day, phrase_groups, *, skip_missing_prose=False, on_skip=None):
    """Resolve unambiguous prose capitalization in model output to exact source.

    Equations are case sensitive. Published scripts still use strict validation;
    this preparation step only copies existing source text, never rewrites it.
    Generation may skip stale prose-only delivery hints with a logged event;
    the text is still narrated normally, using all verified equation readings.
    """
    sources = [source for paper in day['papers'] for source in narrated_fields(paper)]
    groups = []
    for phrase, parts in phrase_map(phrase_groups).items():
        if any(phrase in source for source in sources):
            groups.append(parts)
            continue
        candidates = {match.group() for source in sources
                      for match in re.finditer(re.escape(phrase), source, re.I | re.ASCII)
                      if [item.group() for item in MATH.finditer(match.group())]
                      == [item.group() for item in MATH.finditer(phrase)]}
        if not candidates and skip_missing_prose and not MATH.search(phrase):
            if on_skip is not None:
                on_skip(phrase)
            continue
        if len(candidates) != 1:
            raise ValueError(f'Audio phrase has no unambiguous exact source spelling: {phrase!r}')
        source_phrase = candidates.pop()
        offset = 0
        corrected = []
        for part in parts:
            corrected.append(source_phrase[offset:offset + len(part)])
            offset += len(part) + 1
        groups.append(corrected)
    return validate_phrase_groups(day, groups)


def validate_phrase_groups(day, phrase_groups):
    found = phrase_map(phrase_groups)
    matched = set()
    for paper in day['papers']:
        for source in narrated_fields(paper):
            math = [(match.start(), match.end()) for match in MATH.finditer(source)]
            spans = []
            for phrase, parts in found.items():
                offset = 0
                while (start := source.find(phrase, offset)) != -1:
                    end = start + len(phrase)
                    boundaries = [start, end]
                    position = start
                    for part in parts[:-1]:
                        position += len(part)
                        boundaries.extend((position, position + 1))
                        position += 1
                    if any(left < boundary < right for left, right in math for boundary in boundaries):
                        raise ValueError('Audio phrase groups cannot split math expressions')
                    spans.append((start, end))
                    matched.add(phrase)
                    offset = end
            spans.sort()
            if any(right[0] < left[1] for left, right in zip(spans, spans[1:])):
                raise ValueError('Audio phrase groups cannot overlap')
    if matched != set(found):
        raise ValueError('Audio phrase groups must copy phrases from the digest exactly: '
                         + repr(sorted(set(found) - matched)))
    return [found[phrase] for phrase in sorted(found)]


def make_script(day, pronunciations, version=None, phrase_groups=None):
    if version is None:
        version = 7 if day['date'] >= '2026-11-30' else 6
    if version not in (2, 3, 4, 5, 6, 7):
        raise ValueError('Unsupported narration version')
    if version == 7 and not all(paper.get('abstract') for paper in day['papers']):
        raise ValueError('Narration version 7 requires a summary and abstract for every paper')
    if not isinstance(pronunciations, list):
        raise ValueError('Audio needs an equation pronunciation list')
    found = {}
    for entry in pronunciations:
        if not isinstance(entry, dict) or set(entry) != {'latex', 'spoken'}:
            raise ValueError('Each equation needs exactly latex and spoken fields')
        latex, spoken = entry['latex'], entry['spoken']
        if not isinstance(latex, str) or not isinstance(spoken, str) or not spoken.strip():
            raise ValueError('Empty or invalid equation pronunciation')
        if latex in found:
            raise ValueError('Duplicate equation pronunciation')
        plain = spoken
        if version >= 5:
            # Rhythm controls belong only to math readings, never digest prose.
            if re.search(r'\([^()]*\[p\][^()]*\)', plain):
                raise ValueError('Math rhythm groups cannot contain pauses')
            plain = plain.replace('[p]', ' ')
            groups = re.findall(r'\(([^()]*)\)', plain)
            plain = re.sub(r'\(([^()]*)\)', r'\1', plain)
            if any(not group.strip() for group in groups) or any(character in plain for character in '()'):
                raise ValueError('Math rhythm groups must be nonempty and cannot nest')
        if len(spoken) > 2000 or not plain.strip() or any(character in plain for character in '$\\<>_=+*/^{}[]|~') or re.search(r'[\u0370-\u03ff]', plain):
            raise ValueError('Equation pronunciations must be plain English, not TeX or markup')
        found[latex] = spoken.strip()
    expected = set(expressions(day))
    if version >= 6:
        expected.update(expression for expression in found if is_source_bare_math(day, expression))
    if set(found) != expected:
        raise ValueError('Equation pronunciations must cover every distinct item equation exactly once; '
                         f'missing={sorted(expected - set(found))!r}; extra={sorted(set(found) - expected)!r}')
    script = {'version': version, 'date': day['date'], 'source_hash': audio_source_hash(day),
              'pronunciations': [{'latex': expression, 'spoken': found[expression]} for expression in sorted(found)]}
    if version >= 6:
        script['phrase_groups'] = validate_phrase_groups(day, [] if phrase_groups is None else phrase_groups)
    elif phrase_groups:
        raise ValueError('Audio phrase grouping requires narration version 6')
    return script
