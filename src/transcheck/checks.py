"""The checks, and the report they produce."""

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from .numbers import extract_numbers

SCRIPTS = {"en": "LATIN", "ar": "ARABIC", "am": "ETHIOPIC"}
LANGUAGES = {"en": "English", "ar": "Arabic", "am": "Amharic"}

ERROR = "error"
WARNING = "warning"

# Up to this size a number is often written as a word. Arabic can even fold it
# into the noun: "2 days" is "يومان", with no digit at all.
SPELLED_OUT_MAX = 10

_TAG = re.compile(r"<(/?[A-Za-z][A-Za-z0-9]*)\b[^<>]*>")
_LINK = re.compile(r"https?://[^\s<>\"']+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PLACEHOLDER = re.compile(
    r"\{\{[^{}]+\}\}|\$\{[^{}]+\}|\{[^{}]*\}"
    r"|%\([^()]+\)[sdif]|%(?:\d+\$)?(?:\.\d+)?[sdif@](?![A-Za-z])"
)
_QUESTION = re.compile("[?؟፧]")
_LATIN_AFTER_ARABIC = re.compile(r"(?<=[\u0620-\u065f])\s*([?,;])")
_ARABIC_MARKS = {"?": "؟", ",": "،", ";": "؛"}
# Letter shapes that belong in fonts, usually left behind by copying from a PDF.
# U+FDF0 and up is skipped because it holds real symbols such as ﷺ.
_PRESENTATION = re.compile("[\ufb50-\ufd3d\ufd50-\ufdcf\ufe70-\ufefc]")


@dataclass(frozen=True)
class Segment:
    """One text and its translation."""

    id: str
    source: str
    target: str


@dataclass(frozen=True)
class Finding:
    id: str
    check: str
    severity: str
    message: str


@dataclass
class Report:
    source_lang: str
    target_lang: str
    segments: int
    findings: list[Finding] = field(default_factory=list)

    @property
    def errors(self) -> int:
        return sum(f.severity == ERROR for f in self.findings)

    @property
    def warnings(self) -> int:
        return sum(f.severity == WARNING for f in self.findings)

    @property
    def clean(self) -> int:
        """How many segments have no findings."""
        return self.segments - len({f.id for f in self.findings})


@dataclass(frozen=True)
class _Text:
    """A text with the parts that must survive translation pulled out."""

    raw: str
    prose: str
    tags: Counter
    links: Counter
    placeholders: Counter


def _parse(raw: str) -> _Text:
    # Only names count, since attributes such as title may be translated.
    tags = Counter(f"<{name.lower()}>" for name in _TAG.findall(raw))
    prose = _TAG.sub(" ", raw)
    links = Counter(link.rstrip(".,;:!?)،؛؟።፣") for link in _LINK.findall(prose))
    prose = _LINK.sub(" ", prose)
    placeholders = Counter(_PLACEHOLDER.findall(prose))
    prose = _PLACEHOLDER.sub(" ", prose)
    return _Text(raw, prose, tags, links, placeholders)


def _script_share(text: str, lang: str) -> float | None:
    """Share of the letters written in the language's script, or None without letters."""
    letters = [c for c in text if unicodedata.category(c) in {"Lu", "Ll", "Lt", "Lo"}]
    if not letters:
        return None
    return sum(unicodedata.name(c, "").startswith(SCRIPTS[lang]) for c in letters) / len(letters)


def _listed(counter: Counter) -> str:
    return ", ".join(str(item) for item in counter.elements())


def _difference(source: Counter, target: Counter) -> str:
    parts = []
    if missing := source - target:
        parts.append(f"missing {_listed(missing)}")
    if extra := target - source:
        parts.append(f"unexpected {_listed(extra)}")
    return "; ".join(parts)


Issue = tuple[str, str]


def _check_placeholders(source: _Text, target: _Text, lang: str) -> Iterable[Issue]:
    if diff := _difference(source.placeholders, target.placeholders):
        yield ERROR, diff


def _check_tags(source: _Text, target: _Text, lang: str) -> Iterable[Issue]:
    if diff := _difference(source.tags, target.tags):
        yield ERROR, diff


def _check_links(source: _Text, target: _Text, lang: str) -> Iterable[Issue]:
    # Only a warning, since a translation may link to its own language's page.
    if diff := _difference(source.links, target.links):
        yield WARNING, diff


def _check_numbers(source: _Text, target: _Text, lang: str) -> Iterable[Issue]:
    before = Counter(extract_numbers(source.prose))
    after = Counter(extract_numbers(target.prose))
    if before == after:
        return
    missing, extra = before - after, after - before
    # A small number may be written as a word on one side and in digits on the other.
    one_sided = not (missing and extra)
    spelled_out = one_sided and all(n <= SPELLED_OUT_MAX for n in missing + extra)
    message = _difference(before, after)
    if spelled_out:
        yield WARNING, f"{message} (fine if written as a word)"
    else:
        yield ERROR, message


def _check_language(source: _Text, target: _Text, lang: str) -> Iterable[Issue]:
    share = _script_share(target.prose, lang)
    if share is None:
        return
    if source.prose.split() == target.prose.split():
        # One word may be a name that stays as it is, such as a brand.
        one_word = len(source.prose.split()) == 1
        yield WARNING if one_word else ERROR, "same as the source text"
    elif share == 0:
        yield ERROR, f"contains no {LANGUAGES[lang]} letters"
    elif share < 0.5:
        yield WARNING, f"only {share:.0%} of the letters are {LANGUAGES[lang]}"


def _check_punctuation(source: _Text, target: _Text, lang: str) -> Iterable[Issue]:
    if _QUESTION.search(source.prose) and not _QUESTION.search(target.prose):
        yield WARNING, "the source asks a question but the translation has no question mark"
    if lang == "ar":
        for mark in dict.fromkeys(_LATIN_AFTER_ARABIC.findall(target.prose)):
            yield WARNING, f"use {_ARABIC_MARKS[mark]} instead of {mark}"
    if lang == "am":
        for typed in ("፡፡", "::"):
            if typed in target.prose:
                yield WARNING, f"use the full stop ። instead of two separate marks {typed}"


def _check_characters(source: _Text, target: _Text, lang: str) -> Iterable[Issue]:
    if found := dict.fromkeys(_PRESENTATION.findall(target.raw)):
        codes = ", ".join(f"U+{ord(c):04X}" for c in found)
        yield WARNING, f"font-only letter shapes that break search ({codes}); retype the text"


_PAIR_CHECKS: dict[str, Callable[[_Text, _Text, str], Iterable[Issue]]] = {
    "placeholders": _check_placeholders,
    "tags": _check_tags,
    "links": _check_links,
    "numbers": _check_numbers,
    "language": _check_language,
    "punctuation": _check_punctuation,
    "characters": _check_characters,
}
CHECKS = ("missing", "extra", *_PAIR_CHECKS, "consistency")


def _check_consistency(segments: list[Segment]) -> Iterable[Finding]:
    """Flag a source text that is translated in more than one way."""
    groups: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for segment in segments:
        source, target = " ".join(segment.source.split()), " ".join(segment.target.split())
        if source and target:
            groups[source][target].append(segment.id)
    for versions in groups.values():
        if len(versions) < 2:
            continue
        # The most used version wins; on a tie, the first one does.
        usual = max(versions, key=lambda target: len(versions[target]))
        for target, ids in versions.items():
            if target != usual:
                for id_ in ids:
                    message = f"translated differently in {versions[usual][0]}: {usual}"
                    yield Finding(id_, "consistency", WARNING, message)


def check(
    segments: Iterable[Segment],
    target_lang: str,
    source_lang: str = "en",
    ignore: Iterable[str] = (),
) -> Report:
    """Run every check that is not ignored and return the findings in file order."""
    for lang in (source_lang, target_lang):
        if lang not in LANGUAGES:
            raise ValueError(f"unknown language {lang!r}, expected one of {', '.join(LANGUAGES)}")
    if source_lang == target_lang:
        raise ValueError("the source and target languages are the same")
    ignored = set(ignore)
    if unknown := ignored - set(CHECKS):
        raise ValueError(f"unknown check: {', '.join(sorted(unknown))}")

    segments = list(segments)
    findings = []
    for segment in segments:
        if not segment.target.strip():
            if segment.source.strip():
                findings.append(Finding(segment.id, "missing", ERROR, "no translation"))
            continue
        if not segment.source.strip():
            message = "translation without a source text"
            findings.append(Finding(segment.id, "extra", WARNING, message))
            continue
        source, target = _parse(segment.source), _parse(segment.target)
        for name, run in _PAIR_CHECKS.items():
            findings.extend(Finding(segment.id, name, *i) for i in run(source, target, target_lang))
    findings.extend(_check_consistency(segments))

    order = {segment.id: position for position, segment in enumerate(segments)}
    findings = [f for f in findings if f.check not in ignored]
    findings.sort(key=lambda f: order[f.id])
    return Report(source_lang, target_lang, len(segments), findings)
