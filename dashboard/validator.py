"""Validation of GitHub dashboard data and generated SVG assets."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any
from urllib.parse import urlparse


class DashboardValidationError(ValueError):
    """Raised when dashboard data or SVG output is invalid."""


def _require_integer(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise DashboardValidationError(
            f"{field} must be a non-negative integer."
        )
    return value


def _require_text(value: Any, field: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise DashboardValidationError(f"{field} must be valid text.")
    return value


def _require_github_url(value: Any, field: str) -> str:
    _require_text(value, field)

    parsed = urlparse(value)

    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise DashboardValidationError(
            f"{field} must be an HTTPS URL on github.com."
        )

    return value


def _validate_timestamp(value: Any) -> None:
    _require_text(value, "generated_at")

    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise DashboardValidationError(
            "generated_at must be a valid ISO 8601 timestamp."
        ) from error

    if timestamp.tzinfo is None:
        raise DashboardValidationError(
            "generated_at must include a timezone."
        )


def validate_dashboard_data(data: dict[str, Any]) -> None:
    """Validate the complete dashboard dataset before rendering."""

    if not isinstance(data, dict):
        raise DashboardValidationError("Dashboard data must be a dictionary.")

    _require_text(data.get("username"), "username")
    _validate_timestamp(data.get("generated_at"))

    overview = data.get("overview")
    languages = data.get("languages")
    highlights = data.get("highlights")

    if not isinstance(overview, dict):
        raise DashboardValidationError("overview must be a dictionary.")

    if not isinstance(languages, dict):
        raise DashboardValidationError("languages must be a dictionary.")

    if not isinstance(highlights, list):
        raise DashboardValidationError("highlights must be a list.")

    public_repositories = _require_integer(
        overview.get("public_repositories"), "public_repositories"
    )
    retrieved_repositories = _require_integer(
        overview.get("retrieved_public_repositories"),
        "retrieved_public_repositories",
    )
    original_repositories = _require_integer(
        overview.get("original_repositories"), "original_repositories"
    )

    _require_integer(overview.get("followers"), "followers")
    _require_integer(overview.get("stars"), "stars")
    _require_integer(overview.get("forks"), "forks")

    if public_repositories != retrieved_repositories:
        raise DashboardValidationError(
            "Retrieved public repository count is incomplete."
        )

    if original_repositories > public_repositories:
        raise DashboardValidationError(
            "Original repository count exceeds public repository count."
        )

    available = languages.get("available")

    if not isinstance(available, bool):
        raise DashboardValidationError(
            "languages.available must be a boolean."
        )

    total_bytes = _require_integer(
        languages.get("total_bytes"), "languages.total_bytes"
    )
    repositories_analyzed = _require_integer(
        languages.get("repositories_analyzed"),
        "languages.repositories_analyzed",
    )

    if repositories_analyzed != original_repositories:
        raise DashboardValidationError(
            "Language data is incomplete: not every original public "
            "repository was analyzed."
        )

    language_entries = languages.get("languages")

    if not isinstance(language_entries, list):
        raise DashboardValidationError(
            "languages.languages must be a list."
        )

    if not available:
        if total_bytes != 0 or language_entries:
            raise DashboardValidationError(
                "Unavailable language data must have zero bytes "
                "and an empty language list."
            )
    else:
        if total_bytes <= 0 or not language_entries:
            raise DashboardValidationError(
                "Available language data must contain positive byte counts."
            )

        calculated_total = 0
        calculated_percentages = 0.0
        seen_languages = set()

        for index, entry in enumerate(language_entries):
            field = f"languages.languages[{index}]"

            if not isinstance(entry, dict):
                raise DashboardValidationError(
                    f"{field} must be a dictionary."
                )

            name = _require_text(entry.get("name"), f"{field}.name")
            byte_count = _require_integer(
                entry.get("bytes"), f"{field}.bytes"
            )
            percentage = entry.get("percentage")

            if name in seen_languages:
                raise DashboardValidationError(
                    f"Duplicate language entry: {name}."
                )

            seen_languages.add(name)

            if (
                isinstance(percentage, bool)
                or not isinstance(percentage, (int, float))
                or not 0 <= percentage <= 100
            ):
                raise DashboardValidationError(
                    f"{field}.percentage must be between 0 and 100."
                )

            calculated_total += byte_count
            calculated_percentages += percentage

        if calculated_total != total_bytes:
            raise DashboardValidationError(
                "Language byte counts do not match total_bytes."
            )

        if abs(calculated_percentages - 100.0) > 0.1:
            raise DashboardValidationError(
                "Language percentages do not sum to approximately 100%."
            )

    if len(highlights) > 4:
        raise DashboardValidationError(
            "The dashboard cannot contain more than four highlights."
        )

    seen_repositories = set()

    for index, repository in enumerate(highlights):
        field = f"highlights[{index}]"

        if not isinstance(repository, dict):
            raise DashboardValidationError(
                f"{field} must be a dictionary."
            )

        name = _require_text(repository.get("name"), f"{field}.name")
        full_name = _require_text(
            repository.get("full_name"), f"{field}.full_name"
        )

        if "/" not in full_name:
            raise DashboardValidationError(
                f"{field}.full_name must identify an owner and repository."
            )

        if full_name in seen_repositories:
            raise DashboardValidationError(
                f"Duplicate repository highlight: {full_name}."
            )

        seen_repositories.add(full_name)

        if full_name.rsplit("/", 1)[-1] != name:
            raise DashboardValidationError(
                f"{field}.name does not match its full_name."
            )

        _require_text(
            repository.get("description"), f"{field}.description",
            allow_empty=True,
        )
        _require_github_url(
            repository.get("html_url"), f"{field}.html_url"
        )
        _require_integer(repository.get("stars"), f"{field}.stars")
        _require_integer(repository.get("forks"), f"{field}.forks")

        language = repository.get("language")

        if language is not None:
            _require_text(language, f"{field}.language")

        updated_at = repository.get("updated_at")

        if updated_at is not None:
            _validate_timestamp(updated_at)


def validate_svg(svg_content: str) -> None:
    """Validate SVG/XML syntax and reject embedded active content."""

    if not isinstance(svg_content, str) or not svg_content.strip():
        raise DashboardValidationError("SVG content must not be empty.")

    try:
        root = ET.fromstring(svg_content)
    except ET.ParseError as error:
        raise DashboardValidationError(
            "Generated SVG is not valid XML."
        ) from error

    svg_namespace = "{http://www.w3.org/2000/svg}"

    if root.tag != f"{svg_namespace}svg":
        raise DashboardValidationError(
            "Document root must be an SVG element."
        )

    forbidden_elements = {
        f"{svg_namespace}script",
        f"{svg_namespace}foreignObject",
    }

    for element in root.iter():
        if element.tag in forbidden_elements:
            raise DashboardValidationError(
                "SVG contains a forbidden active-content element."
            )

        for attribute, value in element.attrib.items():
            if attribute.lower().startswith("on"):
                raise DashboardValidationError(
                    "SVG contains an event-handler attribute."
                )

            if attribute in {"href", f"{{http://www.w3.org/1999/xlink}}href"}:
                if not value.startswith("https://github.com/"):
                    raise DashboardValidationError(
                        "SVG contains an unsafe external link."
                    )

    if re.search(r"<!DOCTYPE|<!ENTITY", svg_content, re.IGNORECASE):
        raise DashboardValidationError(
            "SVG must not contain document type or entity declarations."
        )
