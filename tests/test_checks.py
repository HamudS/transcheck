import pytest

from transcheck import Segment, check


def run(source, target, lang="ar", **options):
    report = check([Segment("s1", source, target)], lang, **options)
    return [(f.check, f.severity) for f in report.findings]


@pytest.mark.parametrize(
    ("source", "target", "lang"),
    [
        ("Your order arrives in 3 days.", "يصل طلبك خلال ٣ أيام.", "ar"),
        ("Hello {name}, pay %d at https://a.co.", "مرحبا {name}، ادفع %d عبر https://a.co", "ar"),
        ("<b>Save</b> 50% now", "<b>وفر</b> ٥٠٪ الآن", "ar"),
        ("Do you need help?", "هل تحتاج إلى مساعدة؟", "ar"),
        ("Learn HTML, CSS and Python", "تعلم لغات الويب HTML, CSS وكذلك بايثون", "ar"),
        ("Peace be upon him", "ﷺ", "ar"),
        ("Welcome, {name}!", "እንኳን ደህና መጡ፣ {name}!", "am"),
        ("Return the book in 3 days.", "መጽሐፉን በ፫ ቀናት ውስጥ ይመልሱ።", "am"),
        ("Is the shop open?", "ሱቁ ክፍት ነው?", "am"),
    ],
)
def test_good_translations_pass(source, target, lang):
    assert run(source, target, lang) == []


@pytest.mark.parametrize(
    ("source", "target", "lang", "expected"),
    [
        ("Contact us", " ", "ar", ("missing", "error")),
        ("", "اتصل بنا", "ar", ("extra", "warning")),
        ("Your code is {code}.", "رمزك هو {الرمز}.", "ar", ("placeholders", "error")),
        ("<b>Save</b>", "<b>حفظ", "ar", ("tags", "error")),
        ("See https://a.co/en", "انظر https://a.co/ar", "ar", ("links", "warning")),
        ("Pay 250 riyals.", "ادفع ٢٠٥ ريالات.", "ar", ("numbers", "error")),
        ("Pay 250 riyals.", "ادفع المبلغ.", "ar", ("numbers", "error")),
        ("Wait 2 days.", "انتظر يومين.", "ar", ("numbers", "warning")),
        ("Save changes", "Save  changes", "ar", ("language", "error")),
        ("WhatsApp", "WhatsApp", "ar", ("language", "warning")),
        ("Save changes", "ለውጦችን አስቀምጥ", "ar", ("language", "error")),
        ("Need help?", "تحتاج إلى مساعدة", "ar", ("punctuation", "warning")),
        ("Need help?", "تحتاج إلى مساعدة?", "ar", ("punctuation", "warning")),
        ("Thank you.", "አመሰግናለሁ፡፡", "am", ("punctuation", "warning")),
        ("Hello", "ﻣﺮﺣﺒﺎ", "ar", ("characters", "warning")),
    ],
)
def test_mistakes_are_found(source, target, lang, expected):
    assert run(source, target, lang) == [expected]


def test_into_english():
    assert run("ادفع ٢٥٠ ريالاً.", "Pay 250 riyals.", "en", source_lang="ar") == []


def test_consistency_points_at_the_less_used_version():
    segments = [
        Segment("a", "Cancel", "إلغاء الأمر"),
        Segment("b", "Cancel", "إلغاء"),
        Segment("c", "Cancel", "إلغاء"),
    ]
    findings = check(segments, "ar").findings
    assert [(f.id, f.check) for f in findings] == [("a", "consistency")]
    assert "in b" in findings[0].message


def test_ignore_and_counts():
    segments = [Segment("a", "Pay 250", "ادفع"), Segment("b", "Hi", "مرحبا")]
    report = check(segments, "ar")
    assert (report.errors, report.warnings, report.clean) == (1, 0, 1)
    assert check(segments, "ar", ignore=["numbers"]).findings == []


@pytest.mark.parametrize(
    "options",
    [{"target_lang": "fr"}, {"target_lang": "en"}, {"target_lang": "ar", "ignore": ["x"]}],
)
def test_bad_options(options):
    with pytest.raises(ValueError):
        check([], **options)
