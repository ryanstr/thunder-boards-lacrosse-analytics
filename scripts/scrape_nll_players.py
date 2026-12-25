#!/usr/bin/env python3
"""Scrape player stats from https://nllstats.com/allplayers to CSV or JSON.

The table is rendered by JavaScript, so this drives a headless browser.

Setup:
    pip install playwright
    playwright install chromium

Usage:
    python scrape_nll_players.py                      # current season -> nll_players.csv
    python scrape_nll_players.py --season 2026        # a specific season
    python scrape_nll_players.py -o players.json      # JSON instead of CSV
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

URL = "https://nllstats.com/allplayers"
TIMEOUT_MS = 45_000

# Reads the stats table in one call: header texts, plus text and links per cell.
READ_TABLE_JS = """
() => {
  const clean = el => el.textContent.replace(/\\s+/g, ' ').trim();
  const table = [...document.querySelectorAll('table')].find(t => {
    const heads = [...t.querySelectorAll('th')].map(clean);
    return heads.includes('Name') && heads.includes('GP');
  });
  if (!table) return null;
  return {
    headers: [...table.querySelectorAll('th')].map(clean),
    rows: [...table.querySelectorAll('tr')]
      .map(tr => [...tr.querySelectorAll('td')].map(td => ({
        text: clean(td),
        links: [...td.querySelectorAll('a')].map(a => ({
          text: clean(a), href: a.getAttribute('href') || ''
        })),
      })))
      .filter(cells => cells.length),
  };
}
"""


def read_table(page, old_headers=None):
    """Return the table once it has rows and has stopped changing.

    If old_headers is given, also wait for the headers to differ from them.
    """
    previous = None
    for _ in range(TIMEOUT_MS // 500):
        table = page.evaluate(READ_TABLE_JS)
        ready = table and table["rows"] and table["headers"] != old_headers
        if ready and table == previous:
            return table
        previous = table if ready else None
        page.wait_for_timeout(500)
    raise RuntimeError("The player table did not load; the page may have changed.")


def to_number(text):
    """'16' -> 16, '8.0' -> 8.0, '41.7%' -> 41.7, '' -> None; other text as is."""
    value = text.rstrip("%").replace(",", "")
    if not value:
        return None
    try:
        return float(value) if "." in value else int(value)
    except ValueError:
        return text


def parse_rows(table):
    """Turn the raw table into a list of dicts, one per player."""
    headers = table["headers"]
    players = []
    for cells in table["rows"]:
        if len(cells) != len(headers):
            raise RuntimeError(
                f"Row has {len(cells)} cells but there are {len(headers)} headers."
            )
        player = {}
        for header, cell in zip(headers, cells):
            if header == "Name":
                href = cell["links"][0]["href"] if cell["links"] else ""
                player["Name"] = re.sub(r"\s*\(R\)$", "", cell["text"])
                player["Rookie"] = cell["text"].endswith("(R)")
                player["Player ID"] = parse_qs(urlparse(href).query).get("id", [""])[0]
                player["Player URL"] = urljoin(URL, href) if href else ""
            elif header == "Teams":
                teams = [link["text"] for link in cell["links"]]
                player["Teams"] = "/".join(teams) or cell["text"]
            else:
                player[header] = to_number(cell["text"])
        players.append(player)
    return players


def scrape(season=None, headed=False):
    """Return (page heading, list of player dicts)."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed)
        try:
            page = browser.new_page()
            page.set_default_timeout(TIMEOUT_MS)
            page.goto(f"{URL}?season={season}" if season else URL)

            # The heading ("2027 Players") confirms which season was loaded.
            pattern = re.compile(rf"\b{season}\b" if season else r"Players")
            heading = page.locator("h1", has_text=pattern).first
            heading.wait_for()
            title = heading.inner_text().strip()

            main = read_table(page)
            players = parse_rows(main)

            # This checkbox swaps CTO/FOW/FOA/FO% for assists/TO/blocked columns,
            # so read the table again and merge the two views.
            page.get_by_role("checkbox", name="Show additional stats").check()
            extra = parse_rows(read_table(page, old_headers=main["headers"]))
        finally:
            browser.close()

    def key(player):
        return player["Player ID"] or (player["Name"], player["Teams"])

    extra_by_key = {key(player): player for player in extra}
    if len(extra_by_key) != len(players) or any(
        key(player) not in extra_by_key for player in players
    ):
        raise RuntimeError("The two table views list different players.")
    return title, [{**player, **extra_by_key[key(player)]} for player in players]


def save(players, path):
    if path.suffix.lower() == ".json":
        text = json.dumps(players, indent=2, ensure_ascii=False)
        path.write_text(text, encoding="utf-8")
        return
    # utf-8-sig lets Excel show accented names correctly.
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(players[0]))
        writer.writeheader()
        writer.writerows(players)


def main():
    parser = argparse.ArgumentParser(description="Scrape NLL player stats.")
    parser.add_argument("--season", type=int, help="e.g. 2026 (default: current season)")
    parser.add_argument("-o", "--output", type=Path, default=Path("nll_players.csv"),
                        help="output file ending in .csv or .json")
    parser.add_argument("--headed", action="store_true", help="show the browser window")
    args = parser.parse_args()

    try:
        title, players = scrape(args.season, args.headed)
    except PlaywrightTimeout:
        sys.exit("Timed out waiting for the page. Check the season, or try --headed.")
    except (PlaywrightError, RuntimeError) as error:
        sys.exit(f"Scrape failed: {error}")

    save(players, args.output)
    print(f"{title}: saved {len(players)} players to {args.output}")


if __name__ == "__main__":
    main()