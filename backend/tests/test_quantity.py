import pytest

from app.match.quantity import parse_quantity

PIPE_HALF = dict(unit="length", category="CPVC pipe", subcategory="pipe", size_mm=15, length_m=3.0)
PIPE_UPVC_2 = dict(unit="length", category="uPVC pipe", subcategory="pipe", size_mm=50, length_m=6.0)
FITTING = dict(unit="piece", category="CPVC fitting", subcategory="elbow 90°", size_mm=20)


@pytest.mark.parametrize("text,product,expected", [
    ("10 pcs", FITTING, 10), ("5 nos", FITTING, 5), ("5 Nos.", FITTING, 5), ("qty 40", FITTING, 40),
    ("2 dozen", FITTING, 24), ("3 dz", FITTING, 36), ("1 doz", FITTING, 12), ("25 nag", FITTING, 25),
    ("3 bundle", PIPE_HALF, 30), ("2 bdl", PIPE_UPVC_2, 10), ("12 lengths", PIPE_HALF, 12),
    ("30 mtr", PIPE_HALF, 10), ("60 meter", PIPE_UPVC_2, 10), ("20 pipes", PIPE_HALF, 20),
])
def test_parse(text, product, expected):
    q = parse_quantity(text, **product)
    assert q.quantity == expected and q.exact


def test_metres_not_whole_lengths_round_up_and_flag():
    q = parse_quantity("20 mtr", **PIPE_UPVC_2)  # 20 / 6 = 3.33 -> 4 lengths, needs review
    assert q.quantity == 4 and not q.exact


def test_bundle_on_non_bundled_item_is_flagged():
    q = parse_quantity("2 bundle", **FITTING)
    assert not q.exact


def test_no_number():
    assert parse_quantity("some", **FITTING) is None
