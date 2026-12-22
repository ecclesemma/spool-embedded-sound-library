# Spool Sound Library

A portable sound library and CLI toolkit for importing, generating, and processing audio for embedded devices.

Spool offloads audio decoding, resampling, normalization, and library indexing to a host computer. Audio is stored in a standardized, uncompressed PCM WAV format to minimize processing requirements during playback.

The library and its management tools are intended to reside directly on removable storage. Spool includes a default collection of system sounds and a sample music track.

## Target Systems

Spool is intended for resource constrained systems such as ESP32 and RP2040 based microcontrollers with filesystem access and PCM audio playback capabilities.  Applications include embedded media players, digital alarm clocks, and white noise machines.

### Example Implementation

See [Puck](https://github.com/ecclesemma/puck) for an example of an ESP32-S3 based touchscreen controller with a mono amplifier circuit designed to use Spool's audio library.

## Audio Specifications

All audio is converted to an uncompressed PCM WAV format to simplify playback and minimize computational overhead on embedded devices.

| Property | Specification |
| -------- | ------------  |
| Container| WAV (RIFF)    |
| Encoding | Signed 16-bit little-endian PCM |
| Sample rate | 44,100 Hz  |
| Channels | 1 (mono)      |
| Bitrate  | 705.6 kbps    |
| Storage  | ~5.29 MB/minute |
| Metadata | RIFF INFO     |
| Target integrated loudness | -18 LUFS |
| Maximum true peak | -2 dBTP |

Audio is downmixed to mono, resampled, and normalized during import. Existing metadata is preserved where supported. Procedurally generated ambient sounds are designed for seamless looping.

Loudness is normalized during preprocessing to provide a consistent baseline across the library while preserving source dynamic range where possible. Playback volume is managed by the target device.

## Metadata

Spool organizes audio using embedded RIFF INFO metadata. Existing metadata is preserved during import where supported and automatically assigned to generated audio.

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

Artwork is center-cropped, resized to 192 × 192 pixels, and converted to raw RGB565 format for efficient display on embedded devices.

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

## Usage

## License

Spool Sound Library is distributed under the [MIT License](LICENSE).

Original audio and artwork included with Spool are released under [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

Third-party dependencies and media retain their respective licenses.