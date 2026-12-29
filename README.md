# transcheck

[![CI](https://github.com/HamudS/transcheck/actions/workflows/ci.yml/badge.svg)](https://github.com/HamudS/transcheck/actions/workflows/ci.yml)

Find mistakes in Arabic, Amharic and English translations before your users do.

A price that changed from 250 to 205, or a `{name}` that got translated, is easy to miss when you read hundreds of lines. `transcheck` reads a table or a pair of JSON files and points to the lines that need another look.

It knows how these languages are written. `3`, `٣` and `፫` are the same number, and so are `2,019` and `፳፻፲፱`.

It is pure Python with no dependencies, and your files never leave your computer.

## Install

Needs Python 3.10 or newer.

```bash
pip install git+https://github.com/HamudS/transcheck
```

## Use

With a CSV or TSV that has `source` and `target` columns, and optionally `id`:

```bash
transcheck examples/shop_ar.csv --to ar
```

With a pair of JSON files, the usual layout for app translations:

```bash
transcheck en.json ar.json --to ar
```

The first command prints:

```text
code
  error    placeholders  missing {code}; unexpected {الرمز}
payment
  error    numbers       missing 250; unexpected 205
help
  warning  punctuation   use ؟ instead of ?
save
  error    language      same as the source text
contact
  error    missing       no translation
cancel_form
  warning  consistency   translated differently in cancel_order: إلغاء

4 errors, 2 warnings. 2 of 8 texts clean.
```

## What it checks

| Check | Finds |
| --- | --- |
| `missing` | Texts with no translation |
| `extra` | Translations with no source text |
| `placeholders` | `{name}`, `{{name}}`, `${name}`, `%s` or `%(name)s` lost, added or changed |
| `tags` | HTML tags lost or added |
| `links` | Web and email addresses that differ |
| `numbers` | Numbers that differ, in Western, Arabic-Indic or Ethiopic digits |
| `language` | Text left untranslated, or written in the wrong script |
| `punctuation` | A lost question mark, `?` `,` `;` where Arabic uses `؟` `،` `؛`, and `፡፡` or `::` where Amharic uses `።` |
| `characters` | Arabic letter shapes left by copying from a PDF, which look right but break search |
| `consistency` | One source text translated in different ways |

Findings that are often fine are warnings, not errors. For example, "2 days" is "يومان" in Arabic, with no digit at all, so a small missing number is only a warning.

### Options

| Option | What it does |
| --- | --- |
| `--to`, `--from` | Languages: `ar`, `am` or `en`. `--from` is `en` by default |
| `--ignore` | Skip a check. Repeat it to skip more |
| `--fail-on` | Exit with code 1 on an `error` (default), a `warning`, or `never` |
| `--format` | `text` or `json` |
| `--id-col`, `--source-col`, `--target-col` | Use your own column names |

Exit codes: 0 for success, 1 when `--fail-on` is met, 2 for a problem with the input. This lets it stop a build when a translation is broken.

### From Python

```python
from transcheck import check, load_table

report = check(load_table("shop.csv"), target_lang="ar")
for finding in report.findings:
    print(finding.id, finding.check, finding.message)
```

## Limits

- It checks form, not meaning. A fluent but wrong translation passes, so a person still has to read it.
- Dates and times converted to the Ethiopian calendar or clock are reported as different numbers.
- Large numbers written as words, such as "two hundred", are not recognized.
- ICU plural and select messages are not supported.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

## License

MIT
