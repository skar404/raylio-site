#!/usr/bin/env python3
"""Build the site in every language: python3 _l10n/build.py [--check]

Pages come from _l10n/<page>.html and _l10n/words/<code>.json; the results are committed and not edited by hand.
This file is the same on arrivals.day and raylio.app, the differences are in _l10n/site.json.
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = json.loads((HERE / 'site.json').read_text(encoding='utf-8'))
NAMES = json.loads((HERE / 'languages.json').read_text(encoding='utf-8'))
WORDS = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in sorted((HERE / 'words').glob('*.json'))}
LIKE = {code: words.pop('like') for code, words in WORDS.items() if 'like' in words}
WORDS = {code: {**WORDS['en'], **WORDS.get(LIKE.get(code), {}), **words} for code, words in WORDS.items()}
RTL = {'ar', 'ar-EG', 'he', 'ur', 'pa-Arab'}
NOT_IN_SEARCH = {'fil', 'pcm', 'yue'}  # hreflang takes only two-letter codes

# The menu is the same on every site of malina.page: ten main languages, then a line, then the others by name.
# A regional variant stands next to its language.
FIRST = ['en', 'be', 'uk', 'es', 'de', 'fr', 'pt-BR', 'ja', 'zh-Hans', 'ru']


def by_name(codes):
    return sorted(codes, key=NAMES.get)


def with_regions(codes):
    return [c for code in codes for c in [code, *by_name(r for r, base in LIKE.items() if base == code)]]


MENU = [with_regions(FIRST), with_regions(by_name(set(WORDS) - set(FIRST) - set(LIKE)))]
assert sorted(sum(MENU, [])) == sorted(WORDS) == sorted(NAMES), 'the languages, the words and the menu disagree'


def url(lang, page):
    return ('/' if lang == 'en' else f'/{lang}/') + SITE['pages'][page]['address']


def link_list(page):
    link = '<link rel="alternate" hreflang="{}" href="{}">'
    links = [link.format(l, SITE['base'] + url(l, page)) for l in sum(MENU, []) if l not in NOT_IN_SEARCH]
    return '\n'.join([*links, link.format('x-default', SITE['base'] + url('en', page))])


def menu(lang, page):
    def item(code):
        current = ' aria-current="page"' if code == lang else ''
        return f'<a href="{url(code, page)}" lang="{code}" hreflang="{code}"{current}><bdi>{NAMES[code]}</bdi></a>'
    label = html.escape(WORDS[lang]['language'])
    links = '\n<hr>\n'.join('\n'.join(map(item, group)) for group in MENU)
    return (f'<details class="language-switcher"><summary aria-label="{label}: {NAMES[lang]}"><bdi>{NAMES[lang]}</bdi></summary>'
            f'<nav class="language-menu" aria-label="{label}">\n{links}\n</nav></details>')


def script_words(words):
    """The words arrivals.js puts on the page."""
    chosen = {k: words[k] for k in SITE.get('script_words', [])}
    return '<script type="application/json" id="words">' + json.dumps(chosen, ensure_ascii=False).replace('<', '\\u003c') + '</script>'


def render(lang, page):
    words = WORDS[lang]
    english = LIKE.get(lang, lang) == 'en'
    only_english = SITE['pages'][page].get('english') and not english
    # A page with an English text has one address for search: the English one.
    links = f'<link rel="canonical" href="{SITE["base"]}{url("en" if SITE["pages"][page].get("english") else lang, page)}">'
    if not SITE['pages'][page].get('english'):
        links += '\n' + link_list(page)
    values = {
        'lang': lang, 'dir': 'rtl' if lang in RTL else 'ltr', 'url': SITE['base'] + url(lang, page), 'links': links,
        'studio_url': 'https://malina.page' + url(lang, 'index'),  # malina.page is in the same languages
        'menu': menu(lang, page), 'script_words': script_words(words),
        'english_app': '' if english or not SITE.get('app_in_english') else f' <span>· {words["in_english"]}</span>',
        'main_lang': ' lang="en" dir="ltr"' if only_english else '',
        'only_english': f'<p class="meta" lang="{lang}" dir="auto">{words["page_in_english"]}</p>' if only_english else '',
        'stay_limit_90': words.get('stay_limit', '').replace('{limit}', '90'),
        **{f'{p}_url': url(lang, p) for p in SITE['pages']},
    }

    def fill(match):
        key = match[1]
        if key in values:
            return values[key]
        text = words[key].replace('{support}', url(lang, 'support')).replace('{privacy}', url(lang, 'privacy'))
        if lang in RTL:
            text = text.replace('iOS 17+', '<bdi>iOS 17+</bdi>')
        inside_tag = match.string.rfind('<', 0, match.start()) > match.string.rfind('>', 0, match.start())
        return text.replace('"', '&quot;') if inside_tag else text

    result = re.sub(r'\{\{(\w+)\}\}', fill, (HERE / f'{page}.html').read_text(encoding='utf-8'))
    return re.sub(r'="(/[\w./-]+\.(?:css|js))"', lambda m: f'="{m[1]}?v={version(m[1])}"', result)


def version(path):
    return hashlib.md5((ROOT / path[1:]).read_bytes()).hexdigest()[:10]


def build():
    out = {}
    for lang in WORDS:
        for page in SITE['pages']:
            name = url(lang, page)[1:]
            out[name + 'index.html' if not name or name.endswith('/') else name] = render(lang, page)
    pages = [SITE['base'] + url(l, p) for p, about in SITE['pages'].items() for l in sum(MENU, []) if l == 'en' or not about.get('english')]
    out['sitemap.xml'] = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                          + ''.join(f'  <url><loc>{p}</loc></url>\n' for p in pages) + '</urlset>\n')
    return out


if __name__ == '__main__':
    check = '--check' in sys.argv
    for name, text in build().items():
        path = ROOT / name
        if check:
            assert path.read_text(encoding='utf-8') == text, f'{name} is out of date: run python3 _l10n/build.py'
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
    print(f'{len(WORDS)} languages, {len(SITE["pages"])} pages each')
