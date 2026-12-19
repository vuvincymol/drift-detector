from src.pii import (classify, detect, luhn_valid, name_hint,
                     verhoeff_checksum_digit, verhoeff_valid)


def make_aadhaar():
    base = "23456789012"
    return base + verhoeff_checksum_digit(base)


def test_verhoeff_known_value():
    assert verhoeff_valid("2363")          # classic reference example
    assert not verhoeff_valid("2364")


def test_valid_aadhaar_detected_invalid_rejected():
    good = make_aadhaar()
    assert verhoeff_valid(good)
    assert classify(good) == "aadhaar"
    bad = good[:-1] + str((int(good[-1]) + 1) % 10)
    assert classify(bad) is None


def test_phone_email_pan():
    assert classify("Call 9876543210 now") == "phone_in"
    assert classify("+91 9876543210") == "phone_in"
    assert classify("5876543210") is None          # starts with 5: not an Indian mobile
    assert classify("priya@example.com") == "email"
    assert classify("ABCDE1234F") == "pan"


def test_credit_card_uses_luhn():
    assert luhn_valid("4111111111111111")
    assert classify("4111 1111 1111 1111") == "credit_card"
    assert classify("4111 1111 1111 1112") is None


def test_threshold_and_empty():
    assert detect(["9876543210"] + ["hello"] * 9) == (None, None)   # 10% < 30%
    assert detect(["9876543210"] * 5 + ["hello"] * 5) == ("phone_in", 0.5)
    assert detect([None, None]) == (None, None)


def test_name_hint_uses_tokens_not_substrings():
    assert name_hint("customer.Email") == "email"
    assert name_hint("company") is None      # contains "pan" but is not a token
