from tag_parser import strip_surya_tags


def test_strips_simple_math_tag():
    assert strip_surya_tags("<math>x + 1</math>") == "x + 1"


def test_strips_bold_tag_preserves_content():
    assert strip_surya_tags("<b>bold text</b>") == "bold text"


def test_strips_italic_tag_preserves_content():
    assert strip_surya_tags("<i>italic text</i>") == "italic text"


def test_strips_unknown_tag_preserves_content():
    assert strip_surya_tags("<foo>content</foo>") == "content"


def test_handles_malformed_tag_with_angle_in_content():
    assert strip_surya_tags("a <b>2</b> c") == "a 2 c"


def test_plain_text_passes_through():
    assert strip_surya_tags("Hello world") == "Hello world"


def test_preserves_text_between_tags():
    assert strip_surya_tags("a <b>bold</b> and <i>italic</i> word") == "a bold and italic word"


def test_handles_nested_tags():
    assert strip_surya_tags("<b>outer <i>inner</i> text</b>") == "outer inner text"


def test_handles_unclosed_math_tag():
    assert strip_surya_tags("x <math>y + z") == "x y + z"


def test_handles_self_closing_tag():
    assert strip_surya_tags("text<br/>more") == "textmore"


def test_handles_tag_with_attributes():
    assert strip_surya_tags('<math mode="display">x^2</math>') == "x^2"


def test_handles_orphan_closing_tag():
    assert strip_surya_tags("text</b> more") == "text more"


def test_handles_empty_input():
    assert strip_surya_tags("") == ""


def test_handles_only_tags():
    assert strip_surya_tags("<b></b>") == ""
