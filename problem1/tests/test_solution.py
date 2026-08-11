import subprocess
import sys
from pathlib import Path

import pytest

from solution import middle_two_digits


@pytest.mark.parametrize(
    ("n", "expected"),
    # Source: https://oeis.org/A005150
    [
        (4, 21),
        (5, 12),
        (6, 22),
        (7, 12),
        (8, 21),
        (9, 11),
        (10, 23),
        (11, 12),
        (12, 11),
        (13, 31),
        (14, 21),
        (15, 21),
    ],
)
def test_middle_two_digits(n: int, expected: int) -> None:
    assert middle_two_digits(n) == expected