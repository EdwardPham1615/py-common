"""Gender and identity documents."""

from __future__ import annotations

from typing import Self

import pytest
from pydantic import BaseModel, ValidationError, model_validator

from py_common.utils import Country, Gender, IdDocument, normalize_id_number

PASSPORT = IdDocument.PASSPORT
CITIZEN_ID = IdDocument.VIETNAM_CITIZEN_ID


@pytest.mark.parametrize(
    ("number", "document", "expected"),
    [
        ("B12345", PASSPORT, "B12345"),
        ("b1234567", PASSPORT, "B1234567"),
        (" 123456789 ", PASSPORT, "123456789"),
        ("012345678901", CITIZEN_ID, "012345678901"),
    ],
)
def test_a_valid_number(number: str, document: IdDocument, expected: str) -> None:
    assert normalize_id_number(number, document) == expected


@pytest.mark.parametrize(
    ("number", "document"),
    [
        ("", PASSPORT),
        ("B1234", PASSPORT),
        ("B123456789", PASSPORT),
        ("B-123456", PASSPORT),
        ("B 123456", PASSPORT),
        ("", CITIZEN_ID),
        ("01234567890", CITIZEN_ID),
        ("0123456789012", CITIZEN_ID),
        ("01234567890A", CITIZEN_ID),
        ("٠١٢٣٤٥٦٧٨٩٠١", CITIZEN_ID),
    ],
)
def test_a_wrong_number_is_refused(number: str, document: IdDocument) -> None:
    with pytest.raises(ValueError, match=f"not a valid {document} number"):
        normalize_id_number(number, document)


def test_the_error_does_not_show_the_number() -> None:
    with pytest.raises(ValueError, match="not a valid") as error:
        normalize_id_number("B-123456", PASSPORT)
    assert "123456" not in str(error.value)


@pytest.mark.parametrize("document", IdDocument)
def test_every_document_has_a_rule(document: IdDocument) -> None:
    with pytest.raises(ValueError, match="not a valid"):
        normalize_id_number("", document)


class _Guest(BaseModel):
    gender: Gender
    nationality: Country
    id_document: IdDocument
    id_number: str

    @model_validator(mode="after")
    def check_id_number(self) -> Self:
        self.id_number = normalize_id_number(self.id_number, self.id_document)
        return self


def test_in_a_model() -> None:
    body = {
        "gender": "female",
        "nationality": "vn",
        "id_document": "passport",
        "id_number": "b1234567",
    }
    assert _Guest.model_validate(body).id_number == "B1234567"
    with pytest.raises(ValidationError, match="not a valid vietnam_citizen_id number"):
        _Guest.model_validate(body | {"id_document": "vietnam_citizen_id"})
