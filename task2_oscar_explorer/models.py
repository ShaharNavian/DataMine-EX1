"""
Task 2.1 — ORM models using Peewee.
Schema design:
  - Ceremony  : year_ceremony, year_film  (one ceremony per year)
  - Category  : name (e.g. "ACTOR", "DIRECTING")
  - Person    : name (nominee — actor or director)
  - Film      : name
  - Nomination: ties Ceremony + Category + Person + Film + winner flag

Why Peewee over SQLAlchemy / PonyORM?
  • Lightweight: single file, no session/unit-of-work ceremony.
  • Pythonic API: queries read almost like plain English.
  • SQLite support is first-class with no extra dependencies.
"""

import os
from peewee import (
    SqliteDatabase,
    Model,
    AutoField,
    IntegerField,
    CharField,
    BooleanField,
    ForeignKeyField,
)

DB_PATH = os.path.join(os.path.dirname(__file__), "oscars.db")
db = SqliteDatabase(DB_PATH, pragmas={"journal_mode": "wal", "foreign_keys": 1})


class BaseModel(Model):
    class Meta:
        database = db


class Ceremony(BaseModel):
    id = AutoField()
    year_ceremony = IntegerField()
    year_film = IntegerField()

    class Meta:
        table_name = "ceremony"
        indexes = ((("year_ceremony",), True),)  # unique


class Category(BaseModel):
    id = AutoField()
    name = CharField(unique=True)

    class Meta:
        table_name = "category"


class Person(BaseModel):
    id = AutoField()
    name = CharField(unique=True)

    class Meta:
        table_name = "person"


class Film(BaseModel):
    id = AutoField()
    name = CharField()

    class Meta:
        table_name = "film"


class Nomination(BaseModel):
    id = AutoField()
    ceremony = ForeignKeyField(Ceremony, backref="nominations")
    category = ForeignKeyField(Category, backref="nominations")
    person = ForeignKeyField(Person, backref="nominations", null=True)
    film = ForeignKeyField(Film, backref="nominations")
    winner = BooleanField(default=False)

    class Meta:
        table_name = "nomination"


TABLES = [Ceremony, Category, Person, Film, Nomination]


def init_db():
    db.connect(reuse_if_open=True)
    db.create_tables(TABLES, safe=True)
