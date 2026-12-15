from square import square


def test_square_positive_number():
    assert square(4) == 16


def test_square_negative_number():
    assert square(-3) == 9


def test_square_zero():
    assert square(0) == 0
