from tag_parser import strip_surya_tags


def test_strips_simple_math_tag():
    assert strip_surya_tags("<math>x + 1</math>") == "x + 1"
