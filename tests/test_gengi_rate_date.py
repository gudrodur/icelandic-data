"""Borgun's RateDate stamp: MM/DD/YYYY today, D.M.YYYY before."""
from datetime import date

import pytest

from scripts.gengi import parse_rate_date


def test_current_slash_format_is_month_first():
    assert parse_rate_date("12/19/2026") == date(2026, 12, 19)


def test_slash_format_is_never_read_day_first():
    # 03/04 is 4 March (MM/DD), not 3 April.
    assert parse_rate_date("03/04/2026") == date(2026, 3, 4)


def test_old_dotted_format_is_day_first_and_unpadded():
    assert parse_rate_date("19.12.2026") == date(2026, 12, 19)
    assert parse_rate_date("3.4.2026") == date(2026, 4, 3)


def test_whitespace_is_stripped():
    assert parse_rate_date(" 12/19/2026\n") == date(2026, 12, 19)


@pytest.mark.parametrize("bad", ["19/12/2026", "2026-12-19", "", "12-19-2026", "tomorrow"])
def test_anything_else_is_a_loud_error(bad):
    with pytest.raises(ValueError, match="RateDate"):
        parse_rate_date(bad)
