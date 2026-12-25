"""Turns the plain text of lesson notes into safe HTML for the lesson page.

Staff write plain text. A line in CAPITALS is a heading, "- " and "1. " make lists, and
commands, files and tables (indented, lined up in columns or not written as sentences) are code.
"""
import re
from itertools import groupby

from django.utils.html import conditional_escape, format_html, format_html_join
from django.utils.safestring import mark_safe

BULLET = re.compile(r'[-*•] +(.+)')
NUMBERED = re.compile(r'(\d{1,3})\. +(.+)')
COLUMNS = re.compile(r'\S {2,}\S')
TERM = re.compile(r'([^:.?!]{2,45}): (.+)')
SENTENCE = re.compile(r'(?:\S+ ){3,}\S*\w[)"\']*[.?!]')


def _is_heading(line):
    # "SHORT NAMES, in ~/.ssh/config" and "THE THREE GOALS (CIA)" count too
    letters = [c for c in re.sub(r'\(.*\)|, .*', '', line) if c.isalpha()]
    return len(letters) > 1 and all(c.isupper() for c in letters) and not BULLET.match(line)


def _kinds(lines):
    """What each line of one section is. A section is everything up to an empty line."""
    heading = _is_heading(lines[0])
    body = lines[heading:]
    plain = [line for line in body if not line.startswith('    ')]
    is_list = any(BULLET.match(line) or NUMBERED.match(line) for line in plain)
    # Lined-up columns, or several short lines that are not sentences: commands or a file
    is_code = not is_list and (
        any(line[0] == ' ' or COLUMNS.search(line) for line in plain)
        or len(body) > 1 and sum(not SENTENCE.fullmatch(line) for line in plain) * 2 > len(body)
    )
    if heading:
        yield 'heading', lines[0]
    for line in body:
        if line.startswith('    ') or COLUMNS.search(line) or is_code and not SENTENCE.fullmatch(line):
            yield 'code', line
        elif BULLET.match(line):
            yield 'ul', line
        elif NUMBERED.match(line):
            yield 'ol', line
        else:
            yield 'p', line


def _item(text):
    """The words before a colon are the thing being explained, so they stand out."""
    match = TERM.fullmatch(text)
    return format_html('<strong>{}:</strong> {}', *match.groups()) if match else conditional_escape(text)


def _block(kind, lines):
    if kind == 'heading':
        return format_html('<h3>{}</h3>', lines[0])
    if kind == 'code':
        indent = min(len(line) - len(line.lstrip()) for line in lines)
        text = '\n'.join(line[indent:] for line in lines)
        return format_html('<pre tabindex="0"><code>{}</code></pre>', text)
    if kind == 'ul':
        return format_html('<ul>{}</ul>', format_html_join('', '<li>{}</li>', (
            (_item(BULLET.match(line)[1]),) for line in lines)))
    if kind == 'ol':
        return format_html('<ol start="{}">{}</ol>', NUMBERED.match(lines[0])[1], format_html_join(
            '', '<li>{}</li>', ((NUMBERED.match(line)[2],) for line in lines)))
    return format_html_join('', '<p>{}</p>', ((line,) for line in lines))


def notes_html(text):
    blocks = []
    text = '\n'.join(line.rstrip() for line in text.expandtabs(4).splitlines()).strip('\n')
    for section in re.split(r'\n{2,}', text) if text else []:
        kinds = _kinds(section.split('\n'))
        for kind, lines in groupby(kinds, key=lambda pair: pair[0]):
            blocks.append(_block(kind, [line for _, line in lines]))
    return mark_safe(''.join(blocks))
