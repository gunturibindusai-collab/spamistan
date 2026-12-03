from spam import reasons
from spam.classifier import predicts_spam


def test_model_is_opt_in(monkeypatch):
    text = "Congratulations! You have won a free prize. Claim your cash now!"
    assert predicts_spam(text)
    monkeypatch.setenv("SPAMISTAN_CLASSIFIER", "1")
    assert "SMS classifier" in reasons(text, [])
    assert not predicts_spam("See you at the office tomorrow")
