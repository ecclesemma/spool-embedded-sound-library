# Spool Sound Library

A portable sound library and CLI toolkit for importing, generating, and processing audio for embedded devices.

Spool offloads audio decoding, resampling, normalization, and library indexing to a host computer. Audio is stored in a standardized, uncompressed PCM WAV format to minimize processing requirements during playback.

The library and its management tools are intended to reside directly on removable storage. Spool includes a default collection of system sounds and a sample music track.

## Target Systems

Spool is intended for resource constrained systems such as ESP32 and RP2040 based microcontrollers with filesystem access and PCM audio playback capabilities.  Applications include embedded media players, digital alarm clocks, and white noise machines.

### Example Implementation

See [Puck](https://github.com/ecclesemma/puck) for an example of an ESP32-S3 based touchscreen controller with a mono amplifier circuit designed to use Spool's audio library.

## Audio Specifications

| Property | Specification |
| --- | --- |
| Container | WAV (RIFF) |
| Encoding | Signed 16-bit little-endian PCM |
| Sample rate | 44,100 Hz |
| Channels | 1 (mono) |
| Bitrate | 705.6 kbps |
| Storage | ~5.29 MB/minute |
| Metadata | RIFF INFO |
| Target integrated loudness | -18 LUFS |
| Maximum true peak | -2 dBTP |

Audio is downmixed to mono, resampled, and normalized during import. Normalization prioritizes the true peak ceiling while preserving source dynamic range. Tracks may fall below the target loudness to prevent excessive peaks.

Playback volume is managed by the target device.


## Metadata

Spool organizes audio using embedded RIFF INFO metadata. Existing metadata is preserved during import where supported and automatically assigned to generated audio.

| Field | RIFF INFO Tag | Description |
| --- | --- | --- |
| Title | `INAM` | Track title |
| Artist | `IART` | Performing artist or creator |
| Album | `IPRD` | Album or collection |
| Track number | `ITRK` | Position within the album |
| Genre | `IGNR` | Audio genre |
| Date | `ICRD` | Original recording or release date |
| Comment | `ICMT` | Additional information |
| Date added | `IADD`* | UTC timestamp of library addition |

\* Spool-specific extension

### Cover Art

Cover art is optional and stored per album. Spool automatically extracts embedded artwork during import when available. Images may also be supplied manually.

Artwork is center-cropped, resized to 192 × 192 pixels, and converted to raw RGB565 format for efficient display on constrained devices.

### Library Index

Spool maintains a searchable index of track metadata, playback information, and cover art references in `library.json`. The index is updated automatically when audio is imported or generated and can be rebuilt at any time.


## Directory Structure

Audio files are stored in flat directories and organized using embedded RIFF INFO metadata, including title, artist, album, and genre. The library index is generated from the contents of `music/` and can be rebuilt at any time.

System sounds are excluded from the library index and accessed directly by filename. Spool provides a default collection of system sounds that can be replaced or extended to suit the target device. Filenames follow the `lowercase_snake_case.wav` convention.

| Path | Description |
| --- | --- |
| `music/`           | Imported music and procedurally generated audio. |
| `system/`          | System sounds, including alarms, timers, and notifications. |
| `scripts/`         | Audio processing, generation, and library management modules. |
| `library.json`     | Generated index of the music library. |
| `spool.py`         | Command-line entry point. |

## Installation

## Requirements

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/) (including FFprobe)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) for URL imports

## Usage

Run commands from the root of the sound library.

```sh
python spool.py --help
```

### Import Audio

Import audio from a local file or supported URL.

```sh
python spool.py import "song.mp3"
python spool.py import "https://example.com/audio"
```

Spool retrieves available metadata and prompts for confirmation of the track title and artist. Press Enter to retain an existing value.

Audio is converted, normalized, tagged, and saved to `music/`. Original local files remain unchanged.

Use `-y` or `--yes` to accept extracted metadata without prompting.

```sh
python spool.py import "song.mp3" -y
```

### Inspect Audio

Display track metadata without modifying the file.

```sh
python spool.py inspect "music/song.wav"
```

Use `--raw` to display detailed audio stream and container information from FFprobe.

```sh
python spool.py inspect "music/song.wav" --raw
```

### List Tracks

Display the music library, including track titles, artists, durations, and total playback time.

```sh
python spool.py list
```

Use `-f` or `--files` to include relative file paths.

```sh
python spool.py list --files
```
### Edit Metadata

Edit track metadata interactively.

```sh
python spool.py edit "music/song.wav"
```

Press Enter to retain an existing value or enter `-` to clear an optional field. The track title is required, and the date added is read-only.

Individual fields can also be updated directly.

```sh
python spool.py edit "music/song.wav" --title "Song Title" --artist "Artist"
python spool.py edit "music/song.wav" --album "Album Title" --track 1
python spool.py edit "music/song.wav" --genre "Jazz" --date "1962"
python spool.py edit "music/song.wav" --comment "-"
```

Metadata changes preserve the original audio samples and filename.

Replace or remove cover art.

```sh
python spool.py edit "music/song.wav" --artwork "cover.jpg"
python spool.py edit "music/song.wav" --remove-artwork
```

Tracks belonging to the same album share cover art. Tracks without an album maintain individual artwork.

### Rebuild the Library Index

Reconstruct `library.json` from the audio files in `music/`.

```sh
python spool.py reindex
```

The library index is updated automatically when tracks are imported or edited. Reindexing is useful after manually adding, removing, or renaming files, or when restoring a missing index. It does not modify or convert audio files.

## License

Spool Sound Library is distributed under the [MIT License](LICENSE).

Original audio and artwork included with Spool are released under [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

Third-party dependencies and media retain their respective licenses.