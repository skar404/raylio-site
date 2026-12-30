# raylio.app

Website of [Raylio: UV Index](https://apps.apple.com/app/id6840939084). Plain static files, served by GitHub Pages from `main`.

## Languages

The site is in 64 languages: English at the root, the others under their code (`/de/`, `/zh-Hans/`). The list of languages and the look of the menu are the same on every site of malina.page.

The pages are built from `_l10n/`, do not edit `index.html`, `support/`, `privacy/` or the language folders by hand:

- GitHub Pages leaves out folders that begin with `_`, so `_l10n/` is not on the site. Do not add `.nojekyll`, it would publish them.
- `_l10n/*.html` are the pages with `{{keys}}`, `_l10n/words/<code>.json` the words, `_l10n/site.json` the settings.
- A regional variant such as `es-MX` names its language in `like` and holds only the words that differ.
- `INDEXED_LOCALES` in `site.json` lists the languages for search engines. The others stay on the site and in the menu, but are `noindex` and out of the sitemaps and hreflang; to bring one back, add its code and build. British, Australian and Canadian English point to the main English page, the privacy policy is in no sitemap.
- `python3 _l10n/build.py` writes the pages, `sitemap.xml` and `sitemap-<code>.xml`, `--check` tells whether they are up to date.

The privacy policy is in English only; in the other languages just the header and the footer are translated. The translations are machine-made and have not been read by native speakers.
