from src.clean import drop_running_lines, rebuild_line


def line(*chars):
    """(character, left x, right x) -> characters on one line."""
    return [(c, left, 0.0, right) for c, left, right in chars]


def test_flips_letters_drawn_as_one_shape():
    # "المادة (8)": lam and meem share one x and are stored reversed
    chars = line(("ا", 60, 64), ("م", 50, 60), ("ل", 50, 60), ("ا", 45, 50), ("د", 40, 45),
                 ("ة", 35, 40), (")", 28, 32), ("8", 24, 28), ("(", 20, 24))
    assert rebuild_line(chars) == "المادة (8)"


def test_space_comes_from_the_gap_not_the_stored_space():
    chars = line(("م", 50, 55), (" ", 50, 50), ("ن", 45, 50), ("ع", 37, 42), ("ن", 32, 37))
    assert rebuild_line(chars) == "من عن"


def test_numbers_keep_left_to_right_order():
    chars = line(*[(c, 10 + 4 * i, 14 + 4 * i) for i, c in enumerate("50,000")])
    assert rebuild_line(chars) == "50,000"


def test_drops_title_repeated_on_every_page():
    pages = [["Law title 1", "first"], ["Law title 2", "second"], ["Law title 3", "third"]]
    assert drop_running_lines(pages) == "first\nsecond\nthird"


def test_stretched_letters_add_neither_letters_nor_spaces():
    chars = line(("ص", 50, 56), ("ـ", 42, 50), ("ا", 38, 42), ("ح", 32, 38), ("ب", 26, 32))
    assert rebuild_line(chars) == "صاحب"
