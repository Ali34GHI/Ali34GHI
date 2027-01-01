"""Self-contained bilingual SVG renderer for the GitHub dashboard."""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


LABELS = {
    "en": {
        "title": "GITHUB ANALYTICS",
        "subtitle": "Public profile overview",
        "repositories": "PUBLIC REPOSITORIES",
        "original": "ORIGINAL REPOSITORIES",
        "followers": "FOLLOWERS",
        "stars": "TOTAL STARS",
        "forks": "TOTAL FORKS",
        "languages": "PROGRAMMING LANGUAGE DISTRIBUTION",
        "no_languages": "No language data available",
        "language_note": "Based on code bytes in original public repositories",
        "projects": "REPOSITORY HIGHLIGHTS",
        "no_projects": "No public original repositories available",
        "updated": "Last generated",
        "view": "VIEW REPOSITORY",
        "description": "No description provided",
        "footer": "Data retrieved from the GitHub public API",
    },
    "fr": {
        "title": "ANALYSE GITHUB",
        "subtitle": "Vue d'ensemble du profil public",
        "repositories": "DÉPÔTS PUBLICS",
        "original": "DÉPÔTS ORIGINAUX",
        "followers": "ABONNÉS",
        "stars": "ÉTOILES",
        "forks": "FORKS",
        "languages": "RÉPARTITION DES LANGAGES",
        "no_languages": "Aucune donnée de langage disponible",
        "language_note": "Calculée à partir des octets de code des dépôts publics originaux",
        "projects": "DÉPÔTS À DÉCOUVRIR",
        "no_projects": "Aucun dépôt public original disponible",
        "updated": "Dernière génération",
        "view": "VOIR LE DÉPÔT",
        "description": "Aucune description disponible",
        "footer": "Données issues de l'API publique GitHub",
    },
}


COLORS = {
    "background": "#0d1117",
    "panel": "#161b22",
    "border": "#30363d",
    "text": "#e6edf3",
    "muted": "#8b949e",
    "accent": "#58a6ff",
    "bar_background": "#30363d",
    "success": "#3fb950",
}


def _text(value: Any) -> str:
    """Escape text for safe insertion into SVG/XML."""

    return escape(str(value), quote=True)


def _number(value: Any) -> str:
    """Format integer metrics with thousands separators."""

    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("Dashboard metrics must be non-negative integers.")

    return f"{value:,}"


def _safe_repository_url(value: Any) -> str:
    """Accept only HTTPS links to github.com."""

    if not isinstance(value, str):
        return ""

    parsed = urlparse(value)

    if parsed.scheme != "https" or parsed.hostname != "github.com":
        return ""

    if parsed.username or parsed.password:
        return ""

    return escape(value, quote=True)


def _format_timestamp(value: Any) -> str:
    """Convert the ISO timestamp into a readable UTC timestamp."""

    if not isinstance(value, str):
        raise ValueError("Dashboard generation timestamp is missing.")

    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("Invalid dashboard generation timestamp.") from error

    if timestamp.tzinfo is None:
        raise ValueError("Dashboard timestamp must include a timezone.")

    return timestamp.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _metric_card(x: int, y: int, label: str, value: str) -> str:
    return f"""
    <g>
      <rect x="{x}" y="{y}" width="296" height="104" rx="12"
            fill="{COLORS['panel']}" stroke="{COLORS['border']}"/>
      <text x="{x + 20}" y="{y + 32}" class="metric-label">{_text(label)}</text>
      <text x="{x + 20}" y="{y + 76}" class="metric-value">{_text(value)}</text>
    </g>
    """


def _language_section(data: dict[str, Any], labels: dict[str, str], y: int) -> str:
    language_data = data["languages"]

    parts = [
        f'<text x="32" y="{y}" class="section-title">{_text(labels["languages"])}</text>'
    ]

    if not language_data.get("available"):
        parts.append(
            f'<text x="32" y="{y + 40}" class="muted">'
            f'{_text(labels["no_languages"])}</text>'
        )
        parts.append(
            f'<text x="32" y="{y + 68}" class="small">'
            f'{_text(labels["language_note"])}</text>'
        )
        return "\n".join(parts)

    languages = language_data.get("languages", [])

    if not isinstance(languages, list):
        raise ValueError("Invalid language list.")

    bar_x = 32
    bar_width = 936
    bar_y = y + 24
    bar_height = 13

    total_percentage = 0.0

    for language in languages:
        name = language.get("name")
        percentage = language.get("percentage")

        if not isinstance(name, str) or not name:
            raise ValueError("Invalid language name.")

        if (
            isinstance(percentage, bool)
            or not isinstance(percentage, (int, float))
            or not 0 <= percentage <= 100
        ):
            raise ValueError("Invalid language percentage.")

        total_percentage += percentage

    if not 99.0 <= total_percentage <= 101.0:
        raise ValueError("Language percentages do not sum to approximately 100%.")

    palette = [
        "#58a6ff", "#3fb950", "#d2a8ff", "#f0883e",
        "#f778ba", "#79c0ff", "#a5d6ff", "#e3b341",
    ]

    parts.append(
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_width}" '
        f'height="{bar_height}" rx="6" fill="{COLORS["bar_background"]}"/>'
    )

    current_x = bar_x

    for index, language in enumerate(languages):
        percentage = float(language["percentage"])
        segment_width = bar_width * percentage / total_percentage

        if segment_width > 0:
            parts.append(
                f'<rect x="{current_x:.2f}" y="{bar_y}" '
                f'width="{segment_width:.2f}" height="{bar_height}" '
                f'fill="{palette[index % len(palette)]}"/>'
            )

        current_x += segment_width

    legend_y = bar_y + 42

    for index, language in enumerate(languages):
        column = index % 3
        row = index // 3

        x = 32 + column * 312
        y_position = legend_y + row * 29

        parts.append(
            f'<circle cx="{x + 6}" cy="{y_position - 5}" r="5" '
            f'fill="{palette[index % len(palette)]}"/>'
        )
        parts.append(
            f'<text x="{x + 20}" y="{y_position}" class="legend">'
            f'{_text(language["name"])} · '
            f'{_text(f"{float(language["percentage"]):.1f}")}%'
            f'</text>'
        )

    note_y = legend_y + ((len(languages) + 2) // 3) * 29 + 8

    parts.append(
        f'<text x="32" y="{note_y}" class="small">'
        f'{_text(labels["language_note"])}</text>'
    )

    return "\n".join(parts)


def _repository_section(
    repositories: list[dict[str, Any]],
    labels: dict[str, str],
    y: int,
) -> str:
    parts = [
        f'<text x="32" y="{y}" class="section-title">'
        f'{_text(labels["projects"])}</text>'
    ]

    if not repositories:
        parts.append(
            f'<text x="32" y="{y + 38}" class="muted">'
            f'{_text(labels["no_projects"])}</text>'
        )
        return "\n".join(parts)

    for index, repository in enumerate(repositories[:4]):
        column = index % 2
        row = index // 2

        x = 32 + column * 476
        card_y = y + 18 + row * 118

        name = repository.get("name", "")
        description = repository.get("description") or labels["description"]
        stars = _number(repository.get("stars", 0))
        forks = _number(repository.get("forks", 0))
        language = repository.get("language") or "—"
        url = _safe_repository_url(repository.get("html_url"))

        if not isinstance(name, str) or not name:
            raise ValueError("Repository highlight has an invalid name.")

        if not isinstance(description, str):
            raise ValueError("Repository description must be text.")

        description = description[:105]
        safe_name = name
        safe_description = description

        parts.append(f"""
        <g>
          <rect x="{x}" y="{card_y}" width="456" height="102" rx="10"
                fill="{COLORS['panel']}" stroke="{COLORS['border']}"/>
          <text x="{x + 16}" y="{card_y + 27}" class="repo-name">
            {_text(safe_name)}
          </text>
          <text x="{x + 16}" y="{card_y + 50}" class="repo-description">
            {_text(safe_description)}
          </text>
          <text x="{x + 16}" y="{card_y + 77}" class="repo-meta">
            ★ {stars}   ⑂ {forks}   {_text(language)}
          </text>
          {"<a href=\"" + url + "\" target=\"_blank\">" if url else ""}
          <text x="{x + 440}" y="{card_y + 27}" text-anchor="end"
                class="repo-link">{_text(labels["view"])}</text>
          {"</a>" if url else ""}
        </g>
        """)

    return "\n".join(parts)


def render_dashboard(data: dict[str, Any], language: str = "en") -> str:
    """Render validated dashboard data into a standalone SVG document."""

    if language not in LABELS:
        raise ValueError("Unsupported dashboard language.")

    if not isinstance(data, dict):
        raise ValueError("Dashboard data must be a dictionary.")

    username = data.get("username")

    if not isinstance(username, str) or not username:
        raise ValueError("Dashboard username is missing.")

    overview = data.get("overview")

    if not isinstance(overview, dict):
        raise ValueError("Dashboard overview is missing.")

    labels = LABELS[language]
    timestamp = _format_timestamp(data.get("generated_at"))

    metrics = [
        ("repositories", overview.get("public_repositories")),
        ("original", overview.get("original_repositories")),
        ("followers", overview.get("followers")),
        ("stars", overview.get("stars")),
        ("forks", overview.get("forks")),
    ]

    metric_values = {
        key: _number(value)
        for key, value in metrics
    }

    languages = data.get("languages")
    repositories = data.get("highlights")

    if not isinstance(languages, dict) or not isinstance(repositories, list):
        raise ValueError("Invalid dashboard language or repository data.")

    language_height = 150 + ((len(languages.get("languages", [])) + 2) // 3) * 29
    repository_y = 330 + language_height
    height = repository_y + 285

    cards = [
        _metric_card(32, 104, labels["repositories"], metric_values["repositories"]),
        _metric_card(352, 104, labels["original"], metric_values["original"]),
        _metric_card(672, 104, labels["followers"], metric_values["followers"]),
        _metric_card(192, 224, labels["stars"], metric_values["stars"]),
        _metric_card(512, 224, labels["forks"], metric_values["forks"]),
    ]

    language_svg = _language_section(data, labels, 370)
    repository_svg = _repository_section(repositories, labels, repository_y)

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     xmlns:xlink="http://www.w3.org/1999/xlink"
     width="100%" viewBox="0 0 1000 {height}"
     role="img" aria-labelledby="title description">
  <title id="title">{_text(labels["title"])} — {_text(username)}</title>
  <desc id="description">{_text(labels["subtitle"])}</desc>

  <style>
    text {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI",
                   Arial, sans-serif;
    }}
    .title {{
      fill: {COLORS["text"]};
      font-size: 25px;
      font-weight: 700;
      letter-spacing: 1px;
    }}
    .subtitle {{ fill: {COLORS["muted"]}; font-size: 13px; }}
    .metric-label {{
      fill: {COLORS["muted"]};
      font-size: 11px;
      font-weight: 600;
      letter-spacing: .6px;
    }}
    .metric-value {{
      fill: {COLORS["text"]};
      font-size: 30px;
      font-weight: 700;
    }}
    .section-title {{
      fill: {COLORS["text"]};
      font-size: 16px;
      font-weight: 700;
      letter-spacing: .5px;
    }}
    .muted {{ fill: {COLORS["muted"]}; font-size: 14px; }}
    .small {{ fill: {COLORS["muted"]}; font-size: 11px; }}
    .legend {{ fill: {COLORS["text"]}; font-size: 12px; }}
    .repo-name {{ fill: {COLORS["accent"]}; font-size: 14px; font-weight: 700; }}
    .repo-description {{ fill: {COLORS["muted"]}; font-size: 11px; }}
    .repo-meta {{ fill: {COLORS["text"]}; font-size: 11px; }}
    .repo-link {{ fill: {COLORS["accent"]}; font-size: 10px; }}
    a {{ text-decoration: none; }}
  </style>

  <rect width="1000" height="{height}" rx="16"
        fill="{COLORS["background"]}"/>

  <text x="32" y="43" class="title">{_text(labels["title"])}</text>
  <text x="32" y="68" class="subtitle">
    @{_text(username)} · {_text(labels["subtitle"])}
  </text>

  {''.join(cards)}

  {language_svg}

  {repository_svg}

  <line x1="32" y1="{height - 49}" x2="968" y2="{height - 49}"
        stroke="{COLORS["border"]}"/>

  <text x="32" y="{height - 25}" class="small">
    {_text(labels["footer"])}
  </text>
  <text x="968" y="{height - 25}" text-anchor="end" class="small">
    {_text(labels["updated"])}: {_text(timestamp)}
  </text>
</svg>
"""


def write_dashboard(
    data: dict[str, Any],
    language: str,
    output_path: str | Path,
) -> Path:
    """Render and write one dashboard SVG."""

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    svg = render_dashboard(data, language)

    output.write_text(svg, encoding="utf-8")

    return output
