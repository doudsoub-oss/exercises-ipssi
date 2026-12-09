import csv
from pathlib import Path

from sqlalchemy import Column, Float, ForeignKey, Integer, String, Table, create_engine, func, insert, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

DATA_DIR = Path(__file__).parent / "data"
MS_PER_MINUTE = 60_000


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #

class Base(DeclarativeBase):
    pass


playlist_track = Table(
    "playlist_track",
    Base.metadata,
    Column("playlist_id", ForeignKey("playlists.playlist_id"), primary_key=True),
    Column("track_id", ForeignKey("tracks.track_id"), primary_key=True),
)


class Artist(Base):
    __tablename__ = "artists"

    artist_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str | None]

    albums: Mapped[list["Album"]] = relationship(back_populates="artist")


class Album(Base):
    __tablename__ = "albums"

    album_id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    artist_id: Mapped[int] = mapped_column(ForeignKey("artists.artist_id"))

    artist: Mapped[Artist] = relationship(back_populates="albums")
    tracks: Mapped[list["Track"]] = relationship(back_populates="album")


class Genre(Base):
    __tablename__ = "genres"

    genre_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str | None]

    tracks: Mapped[list["Track"]] = relationship(back_populates="genre")


class Track(Base):
    __tablename__ = "tracks"

    track_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String)
    album_id: Mapped[int | None] = mapped_column(ForeignKey("albums.album_id"))
    genre_id: Mapped[int | None] = mapped_column(ForeignKey("genres.genre_id"))
    composer: Mapped[str | None]
    milliseconds: Mapped[int]
    unit_price: Mapped[float] = mapped_column(Float)

    album: Mapped[Album | None] = relationship(back_populates="tracks")
    genre: Mapped[Genre | None] = relationship(back_populates="tracks")
    playlists: Mapped[list["Playlist"]] = relationship(secondary=playlist_track, back_populates="tracks")
    invoice_lines: Mapped[list["InvoiceLine"]] = relationship(back_populates="track")


class Playlist(Base):
    __tablename__ = "playlists"

    playlist_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str | None]

    tracks: Mapped[list[Track]] = relationship(secondary=playlist_track, back_populates="playlists")


class InvoiceLine(Base):
    __tablename__ = "invoice_line"

    invoice_line_id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(Integer)  # no invoices.csv, so no foreign key
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.track_id"))
    unit_price: Mapped[float] = mapped_column(Float)
    quantity: Mapped[int]

    track: Mapped[Track] = relationship(back_populates="invoice_lines")


# --------------------------------------------------------------------------- #
# Loading the CSV files
# --------------------------------------------------------------------------- #

# Insertion order matters: parents before children (foreign keys).
CSV_FILES = [
    ("artists.csv", Artist.__table__),
    ("albums.csv", Album.__table__),
    ("genres.csv", Genre.__table__),
    ("tracks.csv", Track.__table__),
    ("playlists.csv", Playlist.__table__),
    ("playlist_track.csv", playlist_track),
    ("invoice_line.csv", InvoiceLine.__table__),
]


def _normalize(header: str) -> str:
    """'ArtistId', 'artist_id' and 'artistid' all become 'artistid'."""
    return header.strip().replace("_", "").lower()


def _load_csv(session: Session, path: Path, table: Table) -> None:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = {_normalize(h): h for h in reader.fieldnames or []}

        # Match each table column with its CSV header.
        mapping = {}
        for column in table.columns:
            header = headers.get(_normalize(column.name))
            if header is None:
                raise ValueError(f"{path.name}: no header for column '{column.name}' (headers: {reader.fieldnames})")
            mapping[column.name] = (header, column.type.python_type)

        rows = [
            {name: cast(row[header]) if row[header] != "" else None for name, (header, cast) in mapping.items()}
            for row in reader
        ]
    session.execute(insert(table), rows)


def build_session(data_dir: Path = DATA_DIR) -> Session:
    """Create an in-memory database, load every CSV and return an open session."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = Session(engine)
    for filename, table in CSV_FILES:
        _load_csv(session, data_dir / filename, table)
    session.commit()
    return session


# --------------------------------------------------------------------------- #
# Questions
# --------------------------------------------------------------------------- #

def q1_artists_alphabetical(session: Session) -> list[str]:
    """1. All the artists, in alphabetical order."""
    return list(session.scalars(select(Artist.name).order_by(Artist.name)))


def q2_artists_starting_with_a(session: Session) -> list[str]:
    """2. Artists whose name starts with « A »."""
    return list(session.scalars(select(Artist.name).where(Artist.name.like("A%")).order_by(Artist.name)))


def q3_longest_tracks(session: Session) -> list[tuple[str, float]]:
    """3. The 10 longest tracks: name and duration in minutes."""
    stmt = (
        select(Track.name, func.round(Track.milliseconds / MS_PER_MINUTE, 2))
        .order_by(Track.milliseconds.desc())
        .limit(10)
    )
    return [tuple(row) for row in session.execute(stmt)]


def q4_tracks_per_genre(session: Session) -> list[tuple[str, int]]:
    """4. Number of tracks per genre, from the biggest genre to the smallest."""
    count = func.count(Track.track_id)
    stmt = select(Genre.name, count).outerjoin(Genre.tracks).group_by(Genre.genre_id).order_by(count.desc())
    return [tuple(row) for row in session.execute(stmt)]


def q5_average_track_duration(session: Session) -> float:
    """5. Average duration of a track, in minutes."""
    return round(session.scalar(select(func.avg(Track.milliseconds))) / MS_PER_MINUTE, 2)


def q6_queen_albums(session: Session) -> list[str]:
    """6. All the albums of the artist « Queen »."""
    stmt = select(Album.title).join(Album.artist).where(Artist.name == "Queen").order_by(Album.title)
    return list(session.scalars(stmt))


def q7_artists_with_most_albums(session: Session) -> list[tuple[str, int]]:
    """7. The 10 artists with the most albums, with that number."""
    count = func.count(Album.album_id)
    stmt = (
        select(Artist.name, count)
        .join(Artist.albums)
        .group_by(Artist.artist_id)
        .order_by(count.desc(), Artist.name)
        .limit(10)
    )
    return [tuple(row) for row in session.execute(stmt)]


def q8_longest_albums(session: Session) -> list[tuple[str, float]]:
    """8. The 5 longest albums (sum of the durations of their tracks), in minutes."""
    total = func.sum(Track.milliseconds)
    stmt = (
        select(Album.title, func.round(total / MS_PER_MINUTE, 2))
        .join(Album.tracks)
        .group_by(Album.album_id)
        .order_by(total.desc())
        .limit(5)
    )
    return [tuple(row) for row in session.execute(stmt)]


def q9_iron_maiden_track_count(session: Session) -> int:
    """9. Total number of tracks of « Iron Maiden », all albums included."""
    stmt = (
        select(func.count(Track.track_id))
        .join(Track.album)
        .join(Album.artist)
        .where(Artist.name == "Iron Maiden")
    )
    return session.scalar(stmt)


def q10_brazilian_music_tracks(session: Session) -> list[str]:
    """10. Tracks of the playlist « Brazilian Music »."""
    stmt = (
        select(Track.name)
        .join(Track.playlists)
        .where(Playlist.name == "Brazilian Music")
        .order_by(Track.name)
    )
    return list(session.scalars(stmt))


def q11_top_genres_by_revenue(session: Session) -> list[tuple[str, float]]:
    """11. The 5 genres that earn the most (revenue of a line = unit price × quantity)."""
    revenue = func.sum(InvoiceLine.unit_price * InvoiceLine.quantity)
    stmt = (
        select(Genre.name, func.round(revenue, 2))
        .select_from(InvoiceLine)
        .join(InvoiceLine.track)
        .join(Track.genre)
        .group_by(Genre.genre_id)
        .order_by(revenue.desc())
        .limit(5)
    )
    return [tuple(row) for row in session.execute(stmt)]


def q12_top_artists_by_revenue(session: Session) -> list[tuple[str, float]]:
    """12. The 5 artists that earn the most."""
    revenue = func.sum(InvoiceLine.unit_price * InvoiceLine.quantity)
    stmt = (
        select(Artist.name, func.round(revenue, 2))
        .select_from(InvoiceLine)
        .join(InvoiceLine.track)
        .join(Track.album)
        .join(Album.artist)
        .group_by(Artist.artist_id)
        .order_by(revenue.desc())
        .limit(5)
    )
    return [tuple(row) for row in session.execute(stmt)]


# --------------------------------------------------------------------------- #

QUESTIONS = [
    q1_artists_alphabetical,
    q2_artists_starting_with_a,
    q3_longest_tracks,
    q4_tracks_per_genre,
    q5_average_track_duration,
    q6_queen_albums,
    q7_artists_with_most_albums,
    q8_longest_albums,
    q9_iron_maiden_track_count,
    q10_brazilian_music_tracks,
    q11_top_genres_by_revenue,
    q12_top_artists_by_revenue,
]


def main() -> None:
    with build_session() as session:
        for question in QUESTIONS:
            print(f"\n=== {question.__doc__}")
            result = question(session)
            if isinstance(result, list):
                for item in result:
                    print("  ", item)
            else:
                print("  ", result)


if __name__ == "__main__":
    main()
