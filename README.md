# TextureTrack

TextureTrack works on material inspection records from a two-probe cylinder profiler. It records measured pairs, monitors which fixture is available, and preserves shop release records in SQLite. The command reads newline-delimited requests and emits a response for each line.

```sh
python3.11 -m texture_track --archive shift.sqlite < fixtures/ordinary.ndjson
python3.11 -m unittest discover -s tests -v
```

Use [the measurement contract](SPEC.md) for input and output units. [Release and archival records](docs/ARCHIVE.md) describes reopening a worksheet. Generate a full line-sized work session locally with `python3.11 -m texture_track.workload --max-frame`.
