import argparse
import csv
import time
from datetime import date, datetime
from itertools import islice
from pathlib import Path

from sqlalchemy import Connection, Date, ForeignKey, Table, create_engine, func, insert, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

HERE = Path(__file__).parent
DATA_DIR = HERE / "KboOpenData_0568_2026_12_08_Full"
DB_PATH = HERE / "kbo.db"
BATCH_SIZE = 50_000


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #
# The KBO has three kinds of "entities": enterprises (0xxx.xxx.xxx), their
# establishments (2.xxx.xxx.xxx) and the branches of foreign enterprises
# (9.xxx.xxx.xxx). Denominations, addresses, contacts and activities point at
# any of the three through `entity_number`, so that column cannot carry a
# single foreign key: the relationships to it are declared by hand and are
# read-only (the data is loaded with Core inserts anyway).
#
# Most other columns hold codes whose labels live in the `code` table, under
# the category given in the comment (e.g. JuridicalForm "014" in "FR").

class Base(DeclarativeBase):
    pass


def entity_relationship(target: str, entity_key: str):
    """Read-only one-to-many from an entity to the `target` rows whose entity_number is `entity_key`."""
    return relationship(target, primaryjoin=f"{entity_key} == foreign({target}.entity_number)", viewonly=True)


class Code(Base):
    """Label of a code in one language (FR, NL or DE)."""
    __tablename__ = "code"

    category: Mapped[str] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(primary_key=True)
    language: Mapped[str] = mapped_column(primary_key=True)
    description: Mapped[str]


class Enterprise(Base):
    __tablename__ = "enterprise"

    enterprise_number: Mapped[str] = mapped_column(primary_key=True)
    status: Mapped[str]                     # Status
    juridical_situation: Mapped[str]        # JuridicalSituation
    type_of_enterprise: Mapped[str]         # TypeOfEnterprise: 1 natural person, 2 legal person
    juridical_form: Mapped[str | None]      # JuridicalForm (none for natural persons)
    juridical_form_cac: Mapped[str | None]  # JuridicalForm, under the Code of Companies and Associations
    start_date: Mapped[date]

    establishments: Mapped[list["Establishment"]] = relationship(back_populates="enterprise")
    branches: Mapped[list["Branch"]] = relationship(back_populates="enterprise")
    denominations: Mapped[list["Denomination"]] = entity_relationship("Denomination", "Enterprise.enterprise_number")
    addresses: Mapped[list["Address"]] = entity_relationship("Address", "Enterprise.enterprise_number")
    contacts: Mapped[list["Contact"]] = entity_relationship("Contact", "Enterprise.enterprise_number")
    activities: Mapped[list["Activity"]] = entity_relationship("Activity", "Enterprise.enterprise_number")


class Establishment(Base):
    __tablename__ = "establishment"

    establishment_number: Mapped[str] = mapped_column(primary_key=True)
    start_date: Mapped[date]
    enterprise_number: Mapped[str] = mapped_column(ForeignKey("enterprise.enterprise_number"), index=True)

    enterprise: Mapped[Enterprise] = relationship(back_populates="establishments")
    denominations: Mapped[list["Denomination"]] = entity_relationship("Denomination", "Establishment.establishment_number")
    addresses: Mapped[list["Address"]] = entity_relationship("Address", "Establishment.establishment_number")
    contacts: Mapped[list["Contact"]] = entity_relationship("Contact", "Establishment.establishment_number")
    activities: Mapped[list["Activity"]] = entity_relationship("Activity", "Establishment.establishment_number")


class Branch(Base):
    """Belgian branch of a foreign enterprise (branch.csv, not listed in the statement but part of the extract)."""
    __tablename__ = "branch"

    id: Mapped[str] = mapped_column(primary_key=True)
    start_date: Mapped[date]
    enterprise_number: Mapped[str] = mapped_column(ForeignKey("enterprise.enterprise_number"), index=True)

    enterprise: Mapped[Enterprise] = relationship(back_populates="branches")
    denominations: Mapped[list["Denomination"]] = entity_relationship("Denomination", "Branch.id")
    addresses: Mapped[list["Address"]] = entity_relationship("Address", "Branch.id")


class Denomination(Base):
    __tablename__ = "denomination"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_number: Mapped[str] = mapped_column(index=True)
    language: Mapped[str]                   # Language: 1 FR, 2 NL, 3 DE, 4 EN, 0 unknown
    type_of_denomination: Mapped[str]       # TypeOfDenomination: 001 official name, 002 abbreviation, ...
    denomination: Mapped[str]


class Address(Base):
    __tablename__ = "address"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_number: Mapped[str] = mapped_column(index=True)
    type_of_address: Mapped[str]            # TypeOfAddress: REGO registered office, BAET establishment, ABBR branch
    country_nl: Mapped[str | None]          # empty for Belgian addresses
    country_fr: Mapped[str | None]
    zipcode: Mapped[str | None]
    municipality_nl: Mapped[str | None]
    municipality_fr: Mapped[str | None]
    street_nl: Mapped[str | None]
    street_fr: Mapped[str | None]
    house_number: Mapped[str | None]
    box: Mapped[str | None]
    extra_address_info: Mapped[str | None]
    date_striking_off: Mapped[date | None]


class Contact(Base):
    __tablename__ = "contact"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_number: Mapped[str] = mapped_column(index=True)
    entity_contact: Mapped[str]             # EntityContact: ENT enterprise, EST establishment
    contact_type: Mapped[str]               # ContactType: TEL, EMAIL, WEB, FAX
    value: Mapped[str]


class Activity(Base):
    """No secondary index here on purpose: question 6 adds one on nace_code and compares the plans."""
    __tablename__ = "activity"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_number: Mapped[str]
    activity_group: Mapped[str]             # ActivityGroup: 001 VAT, 003 employer (NSSO), ...
    nace_version: Mapped[str]               # 2003, 2008 or 2025: the code is in category f"Nace{nace_version}"
    nace_code: Mapped[str]
    classification: Mapped[str]             # Classification: MAIN, SECO secondary, ANCI auxiliary


# --------------------------------------------------------------------------- #
# Loading the CSV files
# --------------------------------------------------------------------------- #

# Parents before children (foreign keys).
CSV_FILES = [
    ("code.csv", Code.__table__),
    ("enterprise.csv", Enterprise.__table__),
    ("establishment.csv", Establishment.__table__),
    ("branch.csv", Branch.__table__),
    ("denomination.csv", Denomination.__table__),
    ("address.csv", Address.__table__),
    ("contact.csv", Contact.__table__),
    ("activity.csv", Activity.__table__),
]


def _normalize(header: str) -> str:
    """'EnterpriseNumber' and 'enterprise_number' both become 'enterprisenumber'."""
    return header.strip().replace("_", "").lower()


def _parse_date(value: str) -> date:
    """KBO dates are written dd-mm-yyyy."""
    return datetime.strptime(value, "%d-%m-%Y").date()


def _load_csv(conn: Connection, path: Path, table: Table) -> int:
    """Insert the rows of `path` into `table`, BATCH_SIZE rows at a time. Returns the number of rows."""
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        headers = next(reader)

        # Match each CSV header with its column; the surrogate `id` keys are not in the files.
        columns = {_normalize(column.name): column for column in table.columns}
        fields = []
        for header in headers:
            column = columns.pop(_normalize(header), None)
            if column is None:
                raise ValueError(f"{path.name}: no column for header '{header}' in table '{table.name}'")
            fields.append((column.name, _parse_date if isinstance(column.type, Date) else str))
        missing = [column.name for column in columns.values() if column is not table.autoincrement_column]
        if missing:
            raise ValueError(f"{path.name}: no header for column(s) {missing} (headers: {headers})")

        total = 0
        while batch := [
            {name: convert(value) if value != "" else None for (name, convert), value in zip(fields, row)}
            for row in islice(reader, BATCH_SIZE)
        ]:
            conn.execute(insert(table), batch)
            total += len(batch)
            if total % 1_000_000 < BATCH_SIZE:
                print(f"\r  {table.name}: {total:,} rows", end="", flush=True)
    return total


def build_database(data_dir: Path = DATA_DIR, db_path: Path = DB_PATH) -> None:
    """Create the tables and load every CSV into a new SQLite file at `db_path`.

    The database is written to `<db_path>.partial` and renamed only once everything
    is loaded, so an interrupted build never leaves a half-filled `kbo.db` behind.
    """
    partial = db_path.with_name(db_path.name + ".partial")
    partial.unlink(missing_ok=True)
    engine = create_engine(f"sqlite:///{partial}")
    start = time.perf_counter()
    with engine.connect() as conn:
        # Bulk-load settings: no rollback journal, no fsync. Safe here because a failed
        # build is simply thrown away. They only last for this connection.
        conn.exec_driver_sql("PRAGMA journal_mode = OFF")
        conn.exec_driver_sql("PRAGMA synchronous = OFF")
        conn.exec_driver_sql("PRAGMA cache_size = -262144")  # 256 MiB
        Base.metadata.create_all(conn)
        conn.commit()
        for filename, table in CSV_FILES:
            count = _load_csv(conn, data_dir / filename, table)
            conn.commit()
            print(f"\r  {table.name}: {count:,} rows ({time.perf_counter() - start:.0f} s)")
    engine.dispose()
    partial.replace(db_path)


def build_session(data_dir: Path = DATA_DIR, db_path: Path = DB_PATH, rebuild: bool = False) -> Session:
    """Open a session on the KBO database, building it first if it does not exist yet (or if `rebuild`)."""
    if rebuild or not db_path.exists():
        print(f"Building {db_path.name} from {data_dir} ...")
        build_database(data_dir, db_path)
    return Session(create_engine(f"sqlite:///{db_path}"))


# --------------------------------------------------------------------------- #

def main() -> None:
    parser = argparse.ArgumentParser(description="Load the KBO open-data CSV files into kbo.db.")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR, help="folder holding the KBO CSV files")
    parser.add_argument("--rebuild", action="store_true", help="reload the CSV files even if kbo.db exists")
    args = parser.parse_args()

    with build_session(args.data_dir, rebuild=args.rebuild) as session:
        print("\nRows per table:")
        for _, table in CSV_FILES:
            print(f"  {table.name:<14}{session.scalar(select(func.count()).select_from(table)):>12,}")


if __name__ == "__main__":
    main()
