import json
from pathlib import Path

import pytest

from transcheck.cli import main

EXAMPLES = Path(__file__).parent.parent / "examples"


def write(path, content):
    path.write_text(content, encoding="utf-8")
    return str(path)


def test_arabic_example(capsys):
    assert main([str(EXAMPLES / "shop_ar.csv"), "--to", "ar"]) == 1
    assert "4 errors, 2 warnings. 2 of 8 texts clean." in capsys.readouterr().out


def test_amharic_example_as_json(capsys):
    assert main([str(EXAMPLES / "library_am.csv"), "--to", "am", "--format", "json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert [(f["id"], f["check"]) for f in data["findings"]] == [
        ("books", "numbers"),
        ("thanks", "punctuation"),
    ]


def test_json_pair_with_nested_keys(tmp_path, capsys):
    en = write(tmp_path / "en.json", '{"menu": {"save": "Save", "open": "Open"}, "v": 2}')
    ar = write(tmp_path / "ar.json", '{"menu": {"save": "حفظ", "old": "قديم"}}')
    assert main([en, ar, "--to", "ar"]) == 1
    out = capsys.readouterr().out
    assert "menu.open\n  error    missing" in out
    assert "menu.old\n  warning  extra" in out


def test_fail_on(tmp_path):
    path = write(tmp_path / "t.tsv", "source\ttarget\nWait 2 days\tانتظر يومين\n")
    assert main([path, "--to", "ar"]) == 0
    assert main([path, "--to", "ar", "--fail-on", "warning"]) == 1
    assert main([str(EXAMPLES / "shop_ar.csv"), "--to", "ar", "--fail-on", "never"]) == 0


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("id,source\n1,Hi\n", "no column 'target'"),
        ("id,source,target\n1,a,b\n1,c,d\n", "than once"),
    ],
)
def test_bad_table(tmp_path, capsys, content, message):
    assert main([write(tmp_path / "t.csv", content), "--to", "ar"]) == 2
    assert message in capsys.readouterr().err


def test_bad_json_encoding_and_missing_file(tmp_path, capsys):
    bad = write(tmp_path / "bad.json", "{")
    assert main([bad, bad, "--to", "ar"]) == 2
    latin = tmp_path / "latin.csv"
    latin.write_bytes("source,target\ncafé,x\n".encode("cp1252"))
    assert main([str(latin), "--to", "ar"]) == 2
    assert main([str(tmp_path / "none.csv"), "--to", "ar"]) == 2
    assert "not UTF-8" in capsys.readouterr().err


@pytest.mark.parametrize("args", [["a.json"], ["a.csv", "b.csv"], ["a.csv", "--from", "ar"]])
def test_usage_errors(args):
    with pytest.raises(SystemExit) as error:
        main([*args, "--to", "ar"])
    assert error.value.code == 2
