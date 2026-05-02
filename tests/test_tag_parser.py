from pdf_to_latex.tag_parser import convert_surya_tags_to_latex, escape_latex_outside_math, normalize_unicode, strip_surya_tags


class TestStripSuryaTags:
    def test_strips_simple_math_tag(self):
        assert strip_surya_tags("<math>x + 1</math>") == "x + 1"

    def test_strips_bold_tag_preserves_content(self):
        assert strip_surya_tags("<b>bold text</b>") == "bold text"

    def test_strips_italic_tag_preserves_content(self):
        assert strip_surya_tags("<i>italic text</i>") == "italic text"

    def test_strips_unknown_tag_preserves_content(self):
        assert strip_surya_tags("<foo>content</foo>") == "content"

    def test_handles_tag_with_angle(self):
        assert strip_surya_tags("a <b>2</b> c") == "a 2 c"

    def test_plain_text_passes_through(self):
        assert strip_surya_tags("Hello world") == "Hello world"

    def test_preserves_text_between_tags(self):
        assert strip_surya_tags("a <b>bold</b> and <i>italic</i> word") == "a bold and italic word"

    def test_handles_nested_tags(self):
        assert strip_surya_tags("<b>outer <i>inner</i> text</b>") == "outer inner text"

    def test_handles_unclosed_math_tag(self):
        assert strip_surya_tags("x <math>y + z") == "x y + z"

    def test_handles_self_closing_tag(self):
        assert strip_surya_tags("text<br/>more") == "textmore"

    def test_handles_tag_with_attributes(self):
        assert strip_surya_tags('<math mode="display">x^2</math>') == "x^2"

    def test_handles_orphan_closing_tag(self):
        assert strip_surya_tags("text</b> more") == "text more"

    def test_handles_empty_input(self):
        assert strip_surya_tags("") == ""

    def test_handles_only_tags(self):
        assert strip_surya_tags("<b></b>") == ""


class TestConvertSuryaTagsToLatex:
    def test_converts_math_to_inline_dollar(self):
        assert convert_surya_tags_to_latex("<math>x + 1</math>") == "$x + 1$"

    def test_converts_bold_to_textbf(self):
        assert convert_surya_tags_to_latex("<b>bold</b>") == "\\textbf{bold}"

    def test_converts_italic_to_textit(self):
        assert convert_surya_tags_to_latex("<i>italic</i>") == "\\textit{italic}"

    def test_strips_unknown_tags(self):
        assert convert_surya_tags_to_latex("<foo>content</foo>") == "content"

    def test_handles_nested_known_tags(self):
        assert convert_surya_tags_to_latex("<b>outer <i>inner</i></b>") == "\\textbf{outer \\textit{inner}}"

    def test_handles_mixed_math_and_text(self):
        assert convert_surya_tags_to_latex("Result: <math>\\frac{1}{2}</math> done") == "Result: $\\frac{1}{2}$ done"

    def test_preserves_text_between_tags(self):
        assert convert_surya_tags_to_latex("a <b>bold</b> and <i>italic</i>") == "a \\textbf{bold} and \\textit{italic}"

    def test_handles_unclosed_tag(self):
        assert convert_surya_tags_to_latex("x <math>y") == "x y"

    def test_handles_plain_text(self):
        assert convert_surya_tags_to_latex("Hello world") == "Hello world"

    def test_handles_malformed_tag_in_text(self):
        assert convert_surya_tags_to_latex("a <b>2</b> c") == "a \\textbf{2} c"


class TestEscapeLatexOutsideMath:
    def test_escapes_ampersand_in_plain_text(self):
        assert escape_latex_outside_math("a & b") == "a \\& b"

    def test_escapes_percent_in_plain_text(self):
        assert escape_latex_outside_math("100% done") == "100\\% done"

    def test_escapes_underscore_in_plain_text(self):
        assert escape_latex_outside_math("file_name.txt") == "file\\_name.txt"

    def test_escapes_hash_in_plain_text(self):
        assert escape_latex_outside_math("#hashtag") == "\\#hashtag"

    def test_preserves_latex_braces_from_commands(self):
        assert escape_latex_outside_math("\\textbf{text}") == "\\textbf{text}"

    def test_preserves_math_block_contents(self):
        assert escape_latex_outside_math("a & $x_1 + y_1$ & b") == "a \\& $x_1 + y_1$ \\& b"

    def test_preserves_only_math_block(self):
        assert escape_latex_outside_math("$x_1$") == "$x_1$"

    def test_handles_multiple_math_blocks(self):
        assert escape_latex_outside_math("a_1 & $x_1$ & $y_2$ & z") == "a\\_1 \\& $x_1$ \\& $y_2$ \\& z"

    def test_plain_text_no_math_passes(self):
        assert escape_latex_outside_math("Hello world") == "Hello world"

    def test_empty_string(self):
        assert escape_latex_outside_math("") == ""

    def test_handles_dollar_as_math_delimiter(self):
        assert escape_latex_outside_math("price $50 and $x+1$ math") == "price $50 and $x+1$ math"

    def test_handles_escaped_backslash(self):
        assert escape_latex_outside_math("a \\& b") == "a \\& b"


class TestNormalizeUnicode:
    def test_cyrillic_c_to_latin(self):
        assert normalize_unicode("\u0421.") == "C."

    def test_cyrillic_a_to_latin(self):
        assert normalize_unicode("\u0410") == "A"

    def test_cyrillic_e_to_latin(self):
        assert normalize_unicode("\u0415") == "E"

    def test_cyrillic_o_to_latin(self):
        assert normalize_unicode("\u041e") == "O"

    def test_cyrillic_p_to_latin(self):
        assert normalize_unicode("\u0420") == "P"

    def test_cyrillic_lowercase_to_latin(self):
        assert normalize_unicode("\u0430\u0435\u043e\u0440\u0441\u0445") == "aeopcx"

    def test_em_dash_to_ascii(self):
        assert normalize_unicode("a\u2014b") == "a---b"

    def test_smart_quotes_to_ascii(self):
        assert normalize_unicode("\u201ctext\u201d") == '"text"'

    def test_plain_text_unchanged(self):
        assert normalize_unicode("Hello C. World") == "Hello C. World"

    def test_mixed_cyrillic_and_latin(self):
        assert normalize_unicode("\u0421ontoh Soal") == "Contoh Soal"

    def test_ellipsis_to_ascii(self):
        assert normalize_unicode("tunggu\u2026") == "tunggu..."

    def test_greek_alpha_to_latin(self):
        assert normalize_unicode("\u0391.") == "A."

    def test_greek_beta_to_latin(self):
        assert normalize_unicode("\u0392") == "B"

    def test_strips_control_characters(self):
        assert normalize_unicode("ab\u000bcd") == "abcd"

    def test_preserves_newlines(self):
        assert normalize_unicode("a\nb") == "a\nb"

    def test_preserves_tabs(self):
        assert normalize_unicode("a\tb") == "a\tb"

    def test_arabic_indic_zero_to_ascii(self):
        assert normalize_unicode("\u0660") == "0"

    def test_arabic_indic_digits_to_ascii(self):
        assert normalize_unicode("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669") == "0123456789"
