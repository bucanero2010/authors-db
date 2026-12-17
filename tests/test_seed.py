import pytest

from authors_db import seed


@pytest.fixture(scope="module")
def rows():
    return seed.load_seed()


def by_raw(rows, raw):
    return next(r for r in rows if r.raw_name == raw)


def test_row_count_and_ids(rows):
    assert len(rows) == 650
    assert [r.seed_id for r in rows] == list(range(1, 651))
    assert sum(r.seed_class == seed.EMPTY for r in rows) == 1
    assert rows[239].seed_class == seed.EMPTY


def test_whitespace_and_nbsp(rows):
    assert by_raw(rows, "  Isabel Allende ").normalized_name == "Isabel Allende"
    assert by_raw(rows, "Carmen\xa0Laforet").normalized_name == "Carmen Laforet"
    assert by_raw(rows, "Carmen\xa0Laforet").name_key == "carmen laforet"


def test_nfd_matches_nfc(rows):
    nfd = seed.parse_name(0, "Arturo Pe\u0301rez-Reverte")
    assert nfd.normalized_name == "Arturo Pérez-Reverte"
    assert nfd.name_key == "arturo perez reverte"


def test_catalog_inversion():
    assert seed.parse_name(0, "Goethe, Johann Wolfgang von").normalized_name == (
        "Johann Wolfgang von Goethe"
    )
    assert seed.parse_name(0, "Tolkien, J. R. R.").normalized_name == "J. R. R. Tolkien"
    assert seed.parse_name(0, "Rowling, J.K.").normalized_name == "J. K. Rowling"


def test_uppercase_inverted():
    parsed = seed.parse_name(0, "GARCÍA MÁRQUEZ, GABRIEL")
    assert parsed.normalized_name == "Gabriel García Márquez"
    assert parsed.name_key == "gabriel garcia marquez"


def test_years_are_hints():
    parsed = seed.parse_name(0, "Dumas, Alexandre, 1802-1870")
    assert parsed.normalized_name == "Alexandre Dumas"
    assert parsed.hint_years == (1802, 1870)
    assert parsed.hint_years_text == "1802-1870"


def test_role_in_parentheses():
    parsed = seed.parse_name(0, "Julio Cortázar (traductor)")
    assert parsed.normalized_name == "Julio Cortázar"
    assert parsed.role == "traductor"
    assert parsed.seed_class == seed.PERSON


def test_initials_variants_share_key():
    a = seed.parse_name(0, "J.R.R. Tolkien")
    b = seed.parse_name(0, "J. R. R. Tolkien")
    assert a.name_key == b.name_key == "j r r tolkien"
    assert a.normalized_name == b.normalized_name == "J. R. R. Tolkien"


def test_honorifics_and_suffixes():
    assert seed.parse_name(0, "Sir Arthur Conan Doyle").name_key == "arthur conan doyle"
    assert seed.parse_name(0, "Henry James Sr.").name_key == "henry james sr"
    assert seed.parse_name(0, "Henry James Sr.").name_key != seed.name_key("Henry James")
    assert seed.parse_name(0, "Dr. Seuss").name_key == "dr seuss"
    assert (
        seed.parse_name(0, "Alexandre Dumas fils").name_key
        != seed.parse_name(0, "Alexandre Dumas").name_key
    )


@pytest.mark.parametrize(
    "raw", ["Anónimo", "Desconocido", "Anonymous", "VV.AA.", "Various Authors"]
)
def test_placeholders(raw):
    assert seed.parse_name(0, raw).seed_class == seed.PLACEHOLDER


@pytest.mark.parametrize("raw", ["Real Academia Española", "Lonely Planet"])
def test_organizations(raw):
    assert seed.parse_name(0, raw).seed_class == seed.ORGANIZATION


def test_multi_author():
    parsed = seed.parse_name(0, "Jorge Luis Borges y Adolfo Bioy Casares")
    assert parsed.seed_class == seed.MULTI_AUTHOR
    assert parsed.parts == ("Jorge Luis Borges", "Adolfo Bioy Casares")
    assert seed.parse_name(0, "Santiago Ramón y Cajal").seed_class == seed.PERSON


def test_class_distribution(rows):
    classes = {r.seed_class for r in rows}
    assert classes == {
        seed.PERSON,
        seed.PLACEHOLDER,
        seed.ORGANIZATION,
        seed.MULTI_AUTHOR,
        seed.EMPTY,
    }
    assert sum(r.seed_class == seed.MULTI_AUTHOR for r in rows) == 1
    assert sum(r.seed_class == seed.PLACEHOLDER for r in rows) == 5
    assert sum(r.seed_class == seed.ORGANIZATION for r in rows) == 2


def test_duplicates_collapse_by_key(rows):
    keys = {r.name_key for r in rows if r.seed_class == seed.PERSON}
    assert len(keys) < 649
