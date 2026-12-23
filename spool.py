import argparse
import json
import subprocess
from dataclasses import asdict
from pathlib import Path

import audio_library as audio

IMPORT_FIELDS = ("title", "artist", "album")
EDIT_FIELDS = ("title", "artist", "album", "track", "genre", "date", "copyright", "comment")


def display_metadata(metadata: audio.Metadata) -> None:
    """Display formatted track metadata."""
    for key, value in asdict(metadata).items():
        label = key.replace("_", " ").capitalize()
        print(f"{label:<14} {value or '-'}")


def confirm_metadata(metadata: audio.Metadata, fields: tuple[str, ...] = IMPORT_FIELDS,) -> None:
    """Prompt the user to edit selected metadata fields."""
    print("\nPress Enter to keep a value or '-' to clear it.\n")

    for field in fields:
        current = getattr(metadata, field)
        label = field.replace("_", " ").capitalize()

        while True:
            value = input(f"{label} [{current}]: ").strip()

            if value == "-" and field == "title":
                print("Title is required.")
                continue

            if value == "-":
                setattr(metadata, field, "")
            elif value:
                setattr(metadata, field, value)

            break


def import_audio(args: argparse.Namespace) -> None:
    """Import audio from a URL or local file."""
    print("Retrieving audio...")

    def confirm(metadata: audio.Metadata) -> None:
        if not args.yes:
            confirm_metadata(metadata)
            print()
        print("Converting audio...")

    path = audio.import_audio(args.source, confirm, artwork=args.artwork)
    print(f"Imported: {path.name}")


def inspect(args: argparse.Namespace) -> None:
    """Display audio properties, metadata, or cover art."""
    if args.raw:
        probe = audio.probe_audio(args.source)
        print(json.dumps(probe, indent=4, ensure_ascii=False))
        return

    metadata = audio.extract_metadata(args.source)

    if args.artwork:
        cover = audio.artwork_path(metadata.album, args.source.name)

        if not cover.is_file():
            print("No cover art available.")
            return

        audio.preview_artwork(cover).show()
        return

    display_metadata(metadata)


def edit(args: argparse.Namespace) -> None:
    """Edit embedded metadata and cover art."""
    source = args.source

    if source.suffix.lower() != ".wav":
        raise ValueError("Metadata editing requires a WAV file.")

    metadata = audio.extract_metadata(source)
    original = asdict(metadata)

    updates = {
        field: getattr(args, field)
        for field in EDIT_FIELDS
        if getattr(args, field) is not None
    }

    if updates:
        for field, value in updates.items():
            setattr(metadata, field, "" if value == "-" else value)
    elif not args.artwork and not args.remove_artwork:
        confirm_metadata(metadata, EDIT_FIELDS)

    if not metadata.title.strip():
        raise ValueError("Title is required.")

    changed = asdict(metadata) != original
    in_library = source.resolve().parent == audio.MUSIC_DIR

    if args.artwork or args.remove_artwork:
        if not in_library:
            raise ValueError("Cover art requires a track in the music library.")

        cover = audio.artwork_path(metadata.album, source.name)

        if args.artwork:
            audio.convert_artwork(args.artwork, cover)
        else:
            cover.unlink(missing_ok=True)

    if changed:
        audio.write_metadata(source, metadata)
    elif not args.artwork and not args.remove_artwork:
        print("No changes made.")
        return

    if in_library:
        audio.update_index(source)

    print("Track updated.\n")
    display_metadata(metadata)


def reindex(args: argparse.Namespace) -> None:
    """Rebuild the music library index."""
    print("Rebuilding library index...")

    library = audio.reindex()

    print(f"Indexed {len(library)} tracks.")


def format_duration(seconds: float) -> str:
    """Format playback duration as MM:SS or HH:MM:SS."""
    minutes, seconds = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)

    if hours:
        return f"{hours:02}:{minutes:02}:{seconds:02}"

    return f"{minutes:02}:{seconds:02}"


def list_tracks(args: argparse.Namespace) -> None:
    """Display tracks in the music library."""
    library = audio.load_library()

    if not library:
        print("Library is empty.")
        return

    tracks = sorted(
        library.items(),
        key=lambda item: item[1]["title"].casefold(),
    )

    print(f"{'Title':<36} {'Artist':<24} {'Duration':>8}")
    print("-" * 70)

    for filename, track in tracks:
        title = track["title"]
        artist = track["artist"] or "-"
        duration = format_duration(track["duration"])

        print(f"{title:<36.36} {artist:<24.24} {duration:>8}")

        if args.files:
            print(f"  music/{filename}\n")

    total = sum(track["duration"] for _, track in tracks)
    label = "track" if len(tracks) == 1 else "tracks"

    print(f"\n{len(tracks)} {label} | {format_duration(total)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="spool",
        description="Spool Sound Library",
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    import_parser = commands.add_parser(
        "import",
        help="Import audio from a URL or local file",
    )
    import_parser.add_argument(
        "source",
        help="Audio file path or URL",
    )
    import_parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Accept extracted metadata without prompting",
    )
    import_parser.add_argument(
        "--artwork",
        type=Path,
        help="Supply custom cover art",
    )
    import_parser.set_defaults(func=import_audio)

    inspect_parser = commands.add_parser(
        "inspect",
        help="Inspect audio properties and metadata",
    )

    inspect_parser.add_argument(
        "source",
        type=Path,
        help="Path to an audio file",
    )
    inspect_parser.add_argument(
        "--raw",
        action="store_true",
        help="Display raw audio stream information",
    )

    
    inspect_parser.add_argument(
        "--artwork",
        action="store_true",
        help="Preview stored cover art",
    )
    inspect_parser.set_defaults(func=inspect)

    edit_parser = commands.add_parser(
        "edit",
        help="Edit track metadata",
    )
    edit_parser.add_argument(
        "source",
        type=Path,
        help="Path to a WAV file",
    )

    for field in EDIT_FIELDS:
        edit_parser.add_argument(
            f"--{field}",
            help=f"Set track {field.replace('_', ' ')}",
        )
    artwork_group = edit_parser.add_mutually_exclusive_group()

    artwork_group.add_argument(
        "--artwork",
        type=Path,
        help="Replace track or album cover art",
    )
    artwork_group.add_argument(
        "--remove-artwork",
        action="store_true",
        help="Remove track or shared album cover art",
    )
    edit_parser.set_defaults(func=edit)


    reindex_parser = commands.add_parser(
        "reindex",
        help="Rebuild the music library index",
    )
    reindex_parser.set_defaults(func=reindex)


    list_parser = commands.add_parser(
        "list",
        help="List tracks in the music library",
    )

    list_parser.add_argument(
        "-f",
        "--files",
        action="store_true",
        help="Show relative file paths",
    )

    list_parser.set_defaults(func=list_tracks)

    args = parser.parse_args()

    try:
        args.func(args)
    except subprocess.CalledProcessError as error:
        parser.exit(
            1,
            f"Error: {error.cmd[0]} exited with code {error.returncode}\n",
        )
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    except KeyboardInterrupt:
        parser.exit(130, "\nCancelled.\n")


if __name__ == "__main__":
    main()
