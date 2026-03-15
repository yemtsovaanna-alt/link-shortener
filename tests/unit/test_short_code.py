import string

from src.links.utils import generate_short_code

ALPHABET = string.ascii_letters + string.digits


def test_default_length():
    code = generate_short_code()
    assert len(code) == 8


def test_custom_length():
    for length in [4, 6, 12, 16]:
        code = generate_short_code(length)
        assert len(code) == length


def test_charset():
    for _ in range(100):
        code = generate_short_code()
        assert all(c in ALPHABET for c in code)


def test_uniqueness():
    codes = {generate_short_code() for _ in range(1000)}
    # With 62^8 ≈ 218T combinations, collisions in 1000 draws are astronomically unlikely
    assert len(codes) == 1000


def test_minimum_length():
    code = generate_short_code(1)
    assert len(code) == 1
    assert code in ALPHABET
