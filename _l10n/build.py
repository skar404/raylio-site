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
# Only these languages are in the sitemaps and hreflang, the others are noindex: to bring one back, add it in site.json.
INDEXED_LOCALES = SITE['INDEXED_LOCALES']

# The menu is the same on every site of malina.page: ten main languages, then a line, then the others by name.
# A regional variant stands next to its language.
FIRST = ['en', 'be', 'uk', 'es', 'de', 'fr', 'pt-BR', 'ja', 'zh-Hans', 'ru']


def by_name(codes):
    return sorted(codes, key=NAMES.get)


def with_regions(codes):
    return [c for code in codes for c in [code, *by_name(r for r, base in LIKE.items() if base == code)]]


MENU = [with_regions(FIRST), with_regions(by_name(set(WORDS) - set(FIRST) - set(LIKE)))]
assert sorted(sum(MENU, [])) == sorted(WORDS) == sorted(NAMES), 'the languages, the words and the menu disagree'


def only_english(page):
    """The page has no address in the other languages."""
    return SITE['pages'][page].get('only') == 'en'


def url(lang, page):
    if only_english(page):
        lang = 'en'
    return ('/' if lang == 'en' else f'/{lang}/') + SITE['pages'][page]['address']


def is_english(lang):
    return LIKE.get(lang, lang) == 'en'


def in_search(lang, page):
    """Listed in the sitemap and hreflang: not the policy, and not a page that has no translation."""
    about = SITE['pages'][page]
    return lang in INDEXED_LOCALES and not about.get('policy') and (lang == 'en' or not (about.get('english') or only_english(page)))


def search_links(lang, page):
    """What the head tells a search engine. British, Australian and Canadian English repeat the main English page."""
    lines = [f'<link rel="canonical" href="{SITE["base"]}{url("en" if is_english(lang) else lang, page)}">']
    if not is_english(lang) and not in_search(lang, page):
        lines.insert(0, '<meta name="robots" content="noindex">')
    cluster = [l for l in INDEXED_LOCALES if in_search(l, page)]
    if in_search(lang, page) and len(cluster) > 1:
        lines += [f'<link rel="alternate" hreflang="{code}" href="{SITE["base"]}{url(l, page)}">' for code, l in [*zip(cluster, cluster), ('x-default', 'en')]]
    return '\n'.join(lines)


def app_schema(lang):
    """The app for search engines, in the words of the page."""
    app, words = SITE['app'], WORDS[lang]
    plain = lambda key: html.unescape(re.sub(r'<[^>]+>', '', words[key]))
    data = {
        '@context': 'https://schema.org', '@type': 'SoftwareApplication', '@id': SITE['base'] + '/#application',
        'name': app['name'], 'url': SITE['base'] + url(lang, 'index'), 'inLanguage': lang, 'description': plain('description'),
        'applicationCategory': app['category'], 'operatingSystem': app['systems'], 'softwareRequirements': app['requires'],
        'downloadUrl': app['store'], 'image': SITE['base'] + app['image'], 'isAccessibleForFree': True,
        'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD', 'url': app['store']},
        'author': {'@type': 'Person', 'name': 'Denis Malin', 'url': 'https://malina.page/'},
        'featureList': [plain(key) for key in app['features']],
    }
    return '<script type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False, indent=1).replace('</', '<\\/') + '\n</script>'


def sitemaps():
    """sitemap.xml lists the sitemaps of the languages; hreflang is in HTML only."""
    head, ns = '<?xml version="1.0" encoding="UTF-8"?>\n', ' xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    out = {'sitemap.xml': f'{head}<sitemapindex{ns}' + ''.join(
        f'  <sitemap><loc>{SITE["base"]}/sitemap-{l}.xml</loc></sitemap>\n' for l in INDEXED_LOCALES) + '</sitemapindex>\n'}
    for l in INDEXED_LOCALES:
        out[f'sitemap-{l}.xml'] = f'{head}<urlset{ns}' + ''.join(
            f'  <url><loc>{SITE["base"]}{url(l, p)}</loc></url>\n' for p in SITE['pages'] if in_search(l, p)) + '</urlset>\n'
    return out


def menu(lang, page):
    def item(code):
        current = ' aria-current="page"' if code == lang else ''
        address = url(code, 'index' if only_english(page) and code != lang else page)
        return f'<a href="{address}" lang="{code}" hreflang="{code}"{current}><bdi>{NAMES[code]}</bdi></a>'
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
    english = is_english(lang)
    only_english = SITE['pages'][page].get('english') and not english
    values = {
        'lang': lang, 'dir': 'rtl' if lang in RTL else 'ltr', 'url': SITE['base'] + url(lang, page),
        'links': search_links(lang, page), 'app_schema': app_schema(lang),
        'studio_url': 'https://malina.page' + url(lang, 'index'),  # malina.page is in the same languages
        'menu': menu(lang, page), 'script_words': script_words(words),
        'english_app': '' if english or not SITE.get('app_in_english') else f' <span>· {words["in_english"]}</span>',
        'calculator': f'<p class="calculator-link">{words["calculator"]}</p>'.replace('{calculator}', url(lang, 'calculator')) if english and 'calculator' in SITE['pages'] else '',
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
            if only_english(page) and lang != 'en':
                continue
            name = url(lang, page)[1:]
            out[name + 'index.html' if not name or name.endswith('/') else name] = render(lang, page)
    return {**out, **sitemaps()}


if __name__ == '__main__':
    check = '--check' in sys.argv
    files = build()
    for path in ROOT.glob('sitemap-*.xml'):
        if path.name not in files:
            assert not check, f'{path.name} is of a language that is not in INDEXED_LOCALES'
            path.unlink()
    for name, text in files.items():
        path = ROOT / name
        if check:
            assert path.read_text(encoding='utf-8') == text, f'{name} is out of date: run python3 _l10n/build.py'
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
    print(f'{len(WORDS)} languages, {len(files)} files')
