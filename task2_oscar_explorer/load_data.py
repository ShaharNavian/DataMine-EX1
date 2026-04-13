"""
Task 2.1 — Load the_oscar_award.csv into SQLite via Peewee ORM.
Usage: python load_data.py --csv the_oscar_award.csv
"""

import argparse
import csv
import os
import sys
from models import db, init_db, Ceremony, Category, Person, Film, Nomination


def load(filepath: str) -> None:
    init_db()

    # Clear existing data (safe re-load)
    db.execute_sql("DELETE FROM nomination")
    db.execute_sql("DELETE FROM film")
    db.execute_sql("DELETE FROM person")
    db.execute_sql("DELETE FROM category")
    db.execute_sql("DELETE FROM ceremony")

    ceremony_cache: dict[int, Ceremony] = {}
    category_cache: dict[str, Category] = {}
    person_cache: dict[str, Person] = {}
    film_cache: dict[str, Film] = {}

    rows_loaded = 0
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        with db.atomic():
            for row in reader:
                # --- Ceremony ---
                try:
                    yr_cer = int(row.get("year_ceremony") or row.get("Year") or 0)
                    yr_film = int(row.get("year_film") or row.get("year_ceremony") or yr_cer)
                except (ValueError, TypeError):
                    continue

                if yr_cer not in ceremony_cache:
                    cer, _ = Ceremony.get_or_create(
                        year_ceremony=yr_cer,
                        defaults={"year_film": yr_film},
                    )
                    ceremony_cache[yr_cer] = cer
                cer = ceremony_cache[yr_cer]

                # --- Category ---
                cat_name = (row.get("category") or row.get("Category") or "UNKNOWN").strip().upper()
                if cat_name not in category_cache:
                    cat, _ = Category.get_or_create(name=cat_name)
                    category_cache[cat_name] = cat
                cat = category_cache[cat_name]

                # --- Film ---
                film_name = (row.get("film") or row.get("Film") or row.get("nominee") or "").strip()
                if not film_name:
                    film_name = "Unknown Film"
                if film_name not in film_cache:
                    fi, _ = Film.get_or_create(name=film_name)
                    film_cache[film_name] = fi
                film = film_cache[film_name]

                # --- Winner flag ---
                winner_raw = (row.get("winner") or row.get("Winner") or "False").strip()
                winner = winner_raw.lower() in ("true", "1", "yes", "winner")

                # --- Person(s) ---
                # Group nominations use "/" to separate names (e.g. sound mixing,
                # visual effects).  Split so each person gets their own record.
                raw_name = (row.get("name") or row.get("Name") or "").strip()
                individual_names = [n.strip() for n in raw_name.split("/") if n.strip()] if raw_name else [None]

                for person_name in individual_names:
                    person = None
                    if person_name:
                        if person_name not in person_cache:
                            p, _ = Person.get_or_create(name=person_name)
                            person_cache[person_name] = p
                        person = person_cache[person_name]

                    Nomination.create(
                        ceremony=cer,
                        category=cat,
                        person=person,
                        film=film,
                        winner=winner,
                    )
                    rows_loaded += 1
                    if rows_loaded % 500 == 0:
                        print(f"  Loaded {rows_loaded:,} nominations …", end="\r")

    print(f"\nDone! {rows_loaded:,} nominations loaded.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="Path to the_oscar_award.csv")
    args = parser.parse_args()
    if not os.path.exists(args.csv):
        sys.exit(f"File not found: {args.csv}")
    load(args.csv)


if __name__ == "__main__":
    main()
