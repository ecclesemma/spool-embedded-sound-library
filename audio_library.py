import json
import math
import re
import struct
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parent
MUSIC_DIR = ROOT_DIR / "music"
SYSTEM_DIR = ROOT_DIR / "system"
ARTWORK_DIR = ROOT_DIR / "artwork"
LIBRARY_INDEX = ROOT_DIR / "library.json"

SAMPLE_RATE = 44100
CHANNELS = 1
CODEC = "pcm_s16le"
TARGET_LUFS = -18.0
MAX_TRUE_PEAK = -2.0

AUDIO_FILTER = f"aformat=sample_rates={SAMPLE_RATE}:channel_layouts=mono"

RIFF_TAGS = {
    "title": "INAM",
    "artist": "IART",
    "album": "IPRD",
    "track": "ITRK",
    "genre": "IGNR",
    "date": "ICRD",
    "copyright": "ICOP",
    "comment": "ICMT",
    "added_at": "IADD",
}


@dataclass
class Metadata:
    """Descriptive metadata associated with an audio track."""

    title: str = ""
    artist: str = ""
    album: str = ""
    track: str = ""
    genre: str = ""
    date: str = ""
    copyright: str = ""
    comment: str = ""
    added_at: str = ""


def probe_audio(source: Path) -> dict:
    """
    Retrieve audio stream information and metadata using FFprobe.

    Args:
        source (Path): The path to the audio file to probe.

    Returns:
        dict: A dictionary containing the audio stream information and metadata.
    """

    command = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "a:0",
        "-show_streams",
        "-show_format",
        "-of", "json",
        str(source),
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def extract_metadata(source: Path) -> Metadata:
    """
    Extract embedded and downloaded audio metadata.

    Args:
        source (Path): The audio file to inspect.

    Returns:
        Metadata: The extracted track metadata.
    """
    probe = probe_audio(source)
    streams = probe.get("streams", [])
    if not streams:
        raise ValueError(f"No audio stream found: {source.name}")
    stream_tags = streams[0].get("tags", {})
    format_tags = probe.get("format", {}).get("tags", {})
    tags = {
        key.lower(): value
        for key, value in {**stream_tags, **format_tags}.items()
    }

    info = {}
    info_path = source.with_suffix(".info.json")

    if info_path.is_file():
        with info_path.open(encoding="utf-8") as file:
            info = json.load(file)

    return Metadata(
        title=tags.get("title") or info.get("track") or info.get("title") or source.stem,
        artist=tags.get("artist") or info.get("artist") or "",
        album=tags.get("album") or info.get("album") or "",
        track=str(tags.get("track") or info.get("track_number") or ""),
        genre=tags.get("genre") or info.get("genre") or "",
        date=str(tags.get("date") or info.get("release_date") or info.get("release_year") or ""),
        copyright=tags.get("copyright") or "",
        comment=tags.get("comment") or "",
        added_at=tags.get("iadd") or "",
    )


def _encode_metadata(metadata: Metadata) -> bytes:
    """Encode metadata as a RIFF LIST/INFO chunk."""
    data = bytearray(b"INFO")

    for field, tag in RIFF_TAGS.items():
        value = getattr(metadata, field)

        if not value:
            continue

        encoded = value.encode("utf-8") + b"\x00"

        data.extend(tag.encode("ascii"))
        data.extend(struct.pack("<I", len(encoded)))
        data.extend(encoded)

        if len(encoded) % 2:
            data.append(0)

    return b"LIST" + struct.pack("<I", len(data)) + data


def write_metadata(source: Path, metadata: Metadata) -> None:
    """Replace RIFF INFO metadata while preserving existing audio data."""
    encoded = _encode_metadata(metadata)

    temp = NamedTemporaryFile(dir=source.parent, delete=False)
    temp_path = Path(temp.name)

    try:
        with temp, source.open("rb") as original:
            header = original.read(12)

            if header[:4] != b"RIFF" or header[8:] != b"WAVE":
                raise ValueError("Invalid WAV file.")

            temp.write(header)

            while chunk := original.read(8):
                if len(chunk) != 8:
                    raise ValueError("Invalid RIFF chunk header.")

                tag, size = struct.unpack("<4sI", chunk)
                padded_size = size + (size % 2)

                if tag == b"LIST" and size >= 4:
                    list_type = original.read(4)

                    if list_type == b"INFO":
                        original.seek(padded_size - 4, 1)
                        continue

                    original.seek(-4, 1)

                temp.write(chunk)

                remaining = padded_size

                while remaining:
                    block = original.read(min(remaining, 65536))

                    if not block:
                        raise ValueError("Truncated WAV file.")

                    temp.write(block)
                    remaining -= len(block)

            temp.write(encoded)

            file_size = temp.tell()
            temp.seek(4)
            temp.write(struct.pack("<I", file_size - 8))

        temp_path.replace(source)

    finally:
        temp_path.unlink(missing_ok=True)


def _normalization_gain(source: Path) -> float:
    """Calculate normalization gain in dB without exceeding the true peak ceiling."""
    filters = (
        f"{AUDIO_FILTER},"
        f"loudnorm=I={TARGET_LUFS}:TP={MAX_TRUE_PEAK}:print_format=json"
    )

    command = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i", str(source),
        "-map", "0:a:0",
        "-af", filters,
        "-f", "null",
        "-",
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        encoding="utf-8",
        check=True,
    )

    start = result.stderr.rfind("{")
    end = result.stderr.rfind("}")

    if start == -1 or end < start:
        raise RuntimeError("Unable to retrieve loudness measurements.")

    measurements = json.loads(result.stderr[start:end + 1])

    loudness = float(measurements["input_i"])
    peak = float(measurements["input_tp"])

    if not math.isfinite(peak):
        return 0.0

    peak_gain = MAX_TRUE_PEAK - peak
    loudness_gain = TARGET_LUFS - loudness if math.isfinite(loudness) else 0.0

    return min(loudness_gain, peak_gain)


def convert_audio(source: Path, dest: Path) -> Path:
    """Normalize and convert audio to Spool's playback format."""
    gain = _normalization_gain(source)

    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-n",
        "-i", str(source),
        "-map", "0:a:0",
        "-map_metadata", "-1",
        "-af", f"{AUDIO_FILTER},volume={gain}dB",
        "-ar", str(SAMPLE_RATE),
        "-ac", str(CHANNELS),
        "-c:a", CODEC,
        "-f", "wav",
        str(dest),
    ]

    subprocess.run(command, check=True)

    return dest


def download_audio(url: str, dest: Path) -> Path:
    """Download audio, source metadata, and available artwork."""
    command = [
        "yt-dlp",
        "--quiet",
        "--progress",
        "--progress-delta", "0.5",
        "--progress-template",
        "download:Downloading audio... %(progress._percent_str)s",
        "--no-playlist",
        "--playlist-items", "1",
        "--format", "bestaudio/best",
        "--write-info-json",
        "--write-thumbnail",
        "--print", "after_move:filepath",
        "--output", str(dest / "%(id)s.%(ext)s"),
        "--newline",
        "--",
        url,
    ]

    filepath = None

    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process:
        assert process.stdout is not None

        for line in process.stdout:
            line = line.strip()

            if line.startswith("Downloading audio..."):
                print(f"\r{line}", end="", flush=True)

            elif line:
                filepath = Path(line)

        print()

        if process.wait() != 0:
            raise subprocess.CalledProcessError(process.returncode, command)

    if filepath is None or not filepath.is_file():
        raise RuntimeError("No audio file was downloaded.")

    return filepath


def _track_path(metadata: Metadata) -> Path:
    """Generate a unique filename from track metadata."""
    title = re.sub(r"[\W_]+", "_", metadata.title.lower()).strip("_")
    artist = re.sub(r"[\W_]+", "_", metadata.artist.lower()).strip("_")

    name = title or "untitled"
    path = MUSIC_DIR / f"{name}.wav"

    if path.exists() and artist:
        name = f"{name}_{artist}"
        path = MUSIC_DIR / f"{name}.wav"

    count = 2

    while path.exists():
        path = MUSIC_DIR / f"{name}_{count}.wav"
        count += 1

    return path


def import_audio(source: str, confirm: Callable[[Metadata], None] | None = None,) -> Path:
    """Import a local or remote audio track into the music library."""
    parsed = urlparse(source)
    MUSIC_DIR.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="spool_") as temp:
        if parsed.scheme in ("http", "https") and parsed.netloc:
            path = download_audio(source, Path(temp))
        else:
            path = Path(source).expanduser().resolve()

        if not path.is_file():
            raise FileNotFoundError(f"Audio file not found: {source}")

        metadata = extract_metadata(path)
        if confirm:
            confirm(metadata)
        metadata.added_at = (
            datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )

        destination = _track_path(metadata)

        with TemporaryDirectory(prefix="spool_", dir=MUSIC_DIR) as staging:
            staged_path = Path(staging) / destination.name

            convert_audio(path, staged_path)
            write_metadata(staged_path, metadata)

            if destination.exists():
                raise FileExistsError(f"File already exists: {destination.name}")

            staged_path.rename(destination)

    return destination