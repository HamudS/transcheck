"""Read numbers written with Western, Arabic-Indic or Ethiopic digits."""

import re
from decimal import Decimal

_POSITIONAL = r"\d+(?:[.,٫٬]\d+)*"
_ETHIOPIC = r"[፩-፼]+"
_NUMBER = re.compile(f"{_POSITIONAL}|{_ETHIOPIC}")
_GROUPED = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")


def ethiopic_to_int(text: str) -> int:
    """Convert an Ethiopic numeral such as ፳፻፲፱ to an integer (2019).

    Ethiopic has no zero and no place value. Signs for 1 to 9 and 10 to 90 add
    up to a value below 100, which ፻ multiplies by 100 and ፼ by 10,000.
    A multiplier with nothing in front of it counts as one.
    """
    if not re.fullmatch(_ETHIOPIC, text):
        raise ValueError(f"not an Ethiopic numeral: {text!r}")
    total = 0  # closed by ፼
    group = 0  # closed by ፻ since the last ፼
    small = 0  # tens and units still open
    for char in text:
        offset = ord(char) - ord("፩")
        if offset < 9:
            small += offset + 1
        elif offset < 18:
            small += (offset - 8) * 10
        elif char == "፻":
            group += (small or 1) * 100
            small = 0
        else:
            total = (total + group + small or 1) * 10_000
            group = small = 0
    return total + group + small


def extract_numbers(text: str) -> list[Decimal]:
    """Return every number in the text, in order, whatever digits it uses."""
    found: list[Decimal] = []
    for match in _NUMBER.finditer(text):
        token = match.group()
        if "፩" <= token[0] <= "፼":
            found.append(Decimal(ethiopic_to_int(token)))
            continue
        token = token.replace("٬", ",").replace("٫", ".")
        if _GROUPED.fullmatch(token):
            token = token.replace(",", "")
        for part in token.split(","):
            # More than one dot is a date or a version, not a decimal.
            pieces = part.split(".") if part.count(".") > 1 else [part]
            found.extend(Decimal(piece) for piece in pieces)
    return found
