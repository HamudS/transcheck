from decimal import Decimal

import pytest

from transcheck.numbers import ethiopic_to_int, extract_numbers


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("፩", 1),
        ("፲", 10),
        ("፺፱", 99),
        ("፻", 100),
        ("፻፩", 101),
        ("፪፻", 200),
        ("፲፱፻፺፱", 1999),
        ("፳፻፲፱", 2019),
        ("፼", 10_000),
        ("፻፼", 1_000_000),
        ("፲፪፼፴፬፻፶፮", 123_456),
        ("፼፼", 100_000_000),
    ],
)
def test_ethiopic(text, value):
    assert ethiopic_to_int(text) == value


@pytest.mark.parametrize("text", ["", "12", "፫ቀ"])
def test_ethiopic_rejects_other_text(text):
    with pytest.raises(ValueError):
        ethiopic_to_int(text)


@pytest.mark.parametrize(
    ("text", "values"),
    [
        ("no numbers", []),
        ("1,250.50 riyals", ["1250.5"]),
        ("١٬٢٥٠٫٥٠ ريال", ["1250.5"]),
        ("items 1,2,3", ["1", "2", "3"]),
        ("on 12.05.2026", ["12", "5", "2026"]),
        ("ends with 7.", ["7"]),
        ("በ፫ ቀናት", ["3"]),
    ],
)
def test_extract(text, values):
    assert extract_numbers(text) == [Decimal(value) for value in values]
