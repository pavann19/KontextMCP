"""Redaction must cover original spans, including repeated obfuscated entities."""
import pytest
from app.core.pii_guard import PIIGuard


@pytest.mark.parametrize("position", range(len("person@example.test")))
def test_each_obfuscation_position_is_fully_redacted_twice(position):
    guard = PIIGuard()
    email = "person@example.test"
    sample = email[:position] + "\u200b" + email[position:]
    text = f"Contact {sample}; again {sample}."
    report = guard.mask(text)
    assert guard.ZERO_WIDTH.sub("", report.clean_text) == "Contact [REDACTED_EMAIL]; again [REDACTED_EMAIL]."
    assert report.detected_count == 2
    for match in report.matches:
        assert text[match.start_pos:match.end_pos] == match.original_value


@pytest.mark.parametrize("separator", ["\u200b", "\u200c", "\u200d", "\ufeff", "\u200e", "\u200f", "\u00ad", "\u2060", "\u200a"])
def test_dense_invisible_obfuscation_does_not_leave_sensitive_suffix(separator):
    guard = PIIGuard()
    text = "Before " + separator.join("alice@example.test") + " after."
    assert guard.mask(text).clean_text == "Before [REDACTED_EMAIL] after."


def test_pseudonym_tokens_remain_unique_across_calls_and_sessions():
    guard = PIIGuard()
    originals = [f"person{i}@example.test" for i in range(12)]
    tokens = [guard.pseudonymize(value, "session-one").clean_text for value in originals]
    assert len(set(tokens)) == len(originals)
    assert [guard.depseudonymize(token, "session-one") for token in tokens] == originals
    assert guard.pseudonymize(originals[0], "session-one").clean_text == tokens[0]
    guard.pseudonymize("other@example.test", "session-two")
    assert guard.depseudonymize(tokens[0], "session-one") == originals[0]
    guard.cleanup_session("session-one")
    assert guard.depseudonymize(tokens[0], "session-one") == tokens[0]


def test_obfuscated_pseudonym_roundtrip_preserves_original_bytes():
    guard = PIIGuard()
    original = "Email a\u200blice@exa\u2060mple.test, please."
    report = guard.pseudonymize(original, "one")
    assert "@" not in report.clean_text
    assert guard.depseudonymize(report.clean_text, "one") == original


def test_overlap_covers_entire_sensitive_value():
    guard = PIIGuard()
    text = "Card 0123 4567 8901 2345."
    assert guard.mask(text).clean_text == "Card [REDACTED_CREDIT_CARD]."


def test_zero_width_normalization_keeps_tax_id_validation():
    assert not PIIGuard().mask("ID 12\u200b 345 678 90.").has_pii
