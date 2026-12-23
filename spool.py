import argparse
import json
import subprocess
from dataclasses import asdict
from pathlib import Path

import audio_library as audio


def display_metadata(metadata: audio.Metadata) -> None:
    """Display formatted track metadata."""
    for key, value in asdict(metadata).items():
        label = key.replace("_", " ").capitalize()
        print(f"{label:<14} {value or '-'}")


def confirm_metadata(metadata: audio.Metadata) -> None:
    """Prompt the user to confirm or edit track metadata."""
    print("\nEdit metadata or press Enter to keep the current value.\n")
    metadata.title = input(f"Title [{metadata.title}]: ").strip() or metadata.title
    metadata.artist = input(f"Artist [{metadata.artist}]: ").strip() or metadata.artist
    metadata.album = input(f"Album [{metadata.album}]: ").strip() or metadata.album


def import_audio(args: argparse.Namespace) -> None:
    """Import audio from a URL or local file."""
    print("Retrieving audio...")

    def confirm(metadata: audio.Metadata) -> None:
        if not args.yes:
            confirm_metadata(metadata)
            print()
        print("Converting audio...")

    path = audio.import_audio(args.source, confirm)
    print(f"Imported: {path.name}")


def inspect(args: argparse.Namespace) -> None:
    """Display audio properties and metadata."""
    if args.raw:
        probe = audio.probe_audio(args.source)
        print(json.dumps(probe, indent=4, ensure_ascii=False))
        return

    display_metadata(audio.extract_metadata(args.source))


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

    inspect_parser.set_defaults(func=inspect)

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
