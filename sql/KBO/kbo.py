import time
from datetime import date

from sqlalchemy import Select, and_, func, select, text
from sqlalchemy.orm import Session

from loaddb import Activity, Address, Code, Contact, Denomination, Enterprise, Establishment, build_session

# Codes used by the questions (labels in the `code` table).
REGISTERED_OFFICE = "REGO"  # TypeOfAddress « Siège »
OFFICIAL_NAME = "001"       # TypeOfDenomination « Dénomination »
FRENCH = "1"                # Language « français »
ACTIVE = "AC"               # Status « Actif »
PHONE = "TEL"               # ContactType « Numéro de téléphone »
MAIN_ACTIVITY = "MAIN"      # Classification « Activité principale »
NACE_2025 = "2025"          # activity.nace_version; its codes are in the category "Nace2025"

LABEL_LANGUAGE = "FR"       # language of the labels read from `code`
NACE_CODE_INDEX = "ix_activity_nace_code"

PREVIEW = 10  # rows printed per question


def years_ago(years: int, today: date | None = None) -> date:
    """The same day `years` years before `today` (28 February for a 29 February that no longer exists)."""
    today = today or date.today()
    try:
        return today.replace(year=today.year - years)
    except ValueError:
        return today.replace(year=today.year - years, day=28)


def find_code(session: Session, category: str, description: str) -> str:
    """The code of `category` whose French label is exactly `description` (fails if there is not exactly one)."""
    stmt = select(Code.code).where(
        Code.category == category,
        Code.language == LABEL_LANGUAGE,
        Code.description == description,
    )
    return session.scalars(stmt).one()


# --------------------------------------------------------------------------- #
# Questions
# --------------------------------------------------------------------------- #

def q1_brussels_enterprises(session: Session) -> list[tuple[str, str | None]]:
    """1. Enterprises whose registered office is in Bruxelles, with their official name in French."""
    # Outer join: an enterprise whose official name is only in Dutch (or another
    # language) is still listed, with None as its French name.
    stmt = (
        select(Enterprise.enterprise_number, Denomination.denomination)
        .join(Enterprise.addresses)
        .outerjoin(
            Enterprise.denominations.and_(
                Denomination.type_of_denomination == OFFICIAL_NAME,
                Denomination.language == FRENCH,
            )
        )
        .where(Address.type_of_address == REGISTERED_OFFICE, Address.municipality_fr == "Bruxelles")
        .order_by(Enterprise.enterprise_number)
    )
    return [tuple(row) for row in session.execute(stmt)]


def q2_old_enterprises_without_phone(session: Session) -> list[tuple[str, date]]:
    """2. Active enterprises started more than 100 years ago that have no phone number."""
    # Only the enterprise's own contacts count, not those of its establishments.
    stmt = (
        select(Enterprise.enterprise_number, Enterprise.start_date)
        .where(
            Enterprise.status == ACTIVE,
            Enterprise.start_date < years_ago(100),
            ~Enterprise.contacts.any(Contact.contact_type == PHONE),
        )
        .order_by(Enterprise.start_date, Enterprise.enterprise_number)
    )
    return [tuple(row) for row in session.execute(stmt)]


def q3_most_establishments(session: Session) -> list[tuple[str, int]]:
    """3. The 10 enterprises with the most establishments."""
    count = func.count(Establishment.establishment_number)
    stmt = (
        select(Enterprise.enterprise_number, count)
        .join(Enterprise.establishments)
        .group_by(Enterprise.enterprise_number)
        .order_by(count.desc(), Enterprise.enterprise_number)
        .limit(10)
    )
    return [tuple(row) for row in session.execute(stmt)]


def q4_active_enterprises_per_juridical_form(session: Session) -> list[tuple[str, int]]:
    """4. Number of active enterprises per juridical form (in French), most frequent first."""
    # Natural persons have no juridical form, so the inner join leaves them out.
    count = func.count(Enterprise.enterprise_number)
    stmt = (
        select(Code.description, count)
        .select_from(Enterprise)
        .join(
            Code,
            and_(
                Code.category == "JuridicalForm",
                Code.code == Enterprise.juridical_form,
                Code.language == LABEL_LANGUAGE,
            ),
        )
        .where(Enterprise.status == ACTIVE)
        .group_by(Enterprise.juridical_form, Code.description)
        .order_by(count.desc(), Code.description)
    )
    return [tuple(row) for row in session.execute(stmt)]


def main_activity_stmt(nace_code: str) -> Select:
    """Enterprises whose main NACE 2025 activity is `nace_code` (the query of questions 5 and 6)."""
    return (
        select(Enterprise.enterprise_number)
        .join(Enterprise.activities)
        .where(
            Activity.classification == MAIN_ACTIVITY,
            Activity.nace_version == NACE_2025,
            Activity.nace_code == nace_code,
        )
        # An enterprise has one main activity per activity group (VAT, NSSO...),
        # so the same code can appear on several of its rows.
        .distinct()
        .order_by(Enterprise.enterprise_number)
    )


def full_service_restaurant_code(session: Session) -> str:
    """NACE 2025 code of « Restauration à service complet » (56111; Nace2008 uses the same label for 56101)."""
    return find_code(session, f"Nace{NACE_2025}", "Restauration à service complet")


def q5_full_service_restaurants(session: Session) -> list[str]:
    """5. Enterprises whose main activity (NACE 2025) is « Restauration à service complet »."""
    return list(session.scalars(main_activity_stmt(full_service_restaurant_code(session))))


def _query_plan(session: Session, stmt: Select) -> list[str]:
    """SQLite's EXPLAIN QUERY PLAN for `stmt`, one line per step."""
    sql = stmt.compile(session.get_bind(), compile_kwargs={"literal_binds": True})
    return [row.detail for row in session.execute(text(f"EXPLAIN QUERY PLAN {sql}"))]


def _run_time(session: Session, stmt: Select) -> float:
    start = time.perf_counter()
    session.execute(stmt).all()
    return time.perf_counter() - start


def q6_nace_code_index(session: Session) -> dict[str, list[str]]:
    """6. Query plan of question 5 without, then with, an index on activity.nace_code."""
    stmt = main_activity_stmt(full_service_restaurant_code(session))

    # Start from the "before" state, even if a previous run already created the index.
    session.execute(text(f"DROP INDEX IF EXISTS {NACE_CODE_INDEX}"))
    session.commit()
    before = f"without index ({_run_time(session, stmt):.2f} s)"
    plans = {before: _query_plan(session, stmt)}

    session.execute(text(f"CREATE INDEX {NACE_CODE_INDEX} ON activity (nace_code)"))
    session.commit()
    after = f"with index ({_run_time(session, stmt):.2f} s)"
    plans[after] = _query_plan(session, stmt)
    return plans


# --------------------------------------------------------------------------- #

QUESTIONS = [
    q1_brussels_enterprises,
    q2_old_enterprises_without_phone,
    q3_most_establishments,
    q4_active_enterprises_per_juridical_form,
    q5_full_service_restaurants,
    q6_nace_code_index,
]


def main() -> None:
    with build_session() as session:
        for question in QUESTIONS:
            print(f"\n=== {question.__doc__}")
            result = question(session)
            if isinstance(result, dict):
                for label, lines in result.items():
                    print(f"   {label}:")
                    for line in lines:
                        print("     ", line)
            elif isinstance(result, list):
                print(f"   {len(result):,} rows, first {min(PREVIEW, len(result))}:")
                for item in result[:PREVIEW]:
                    print("  ", item)
            else:
                print("  ", result)


if __name__ == "__main__":
    main()
